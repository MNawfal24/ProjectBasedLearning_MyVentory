<script setup>
import { Head, useForm } from '@inertiajs/vue3';
import { computed, watch } from 'vue';
import { Badge } from '@/Components/ui/badge';
import { Button } from '@/Components/ui/button';
import { Input } from '@/Components/ui/input';
import { Label } from '@/Components/ui/label';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/Components/ui/table';
import AppLayout from '../../Layouts/AppLayout.vue';
import Icon from '../../Components/Icon.vue';
import PageHeader from '../../Components/PageHeader.vue';
import Pagination from '../../Components/Pagination.vue';
import Panel from '../../Components/Panel.vue';
import { formatDateTime } from '../../format';

const props = defineProps({
    notifications: { type: Object, required: true },
    devices: { type: Array, required: true },
    users: { type: Array, required: true },
});

const form = useForm({
    title: '',
    body: '',
    target_type: 'all',
    user_id: '',
});

const typeLabels = {
    low_stock: 'Stok menipis',
    out_of_stock: 'Stok habis',
    custom: 'Pesan admin',
};

const typeVariants = {
    low_stock: 'warning',
    out_of_stock: 'destructive',
    custom: 'default',
};

const deviceCount = computed(() => props.devices.length);
const userDevices = computed(() => {
    const counts = new Map();
    props.devices.forEach((device) => {
        counts.set(device.user_id, (counts.get(device.user_id) ?? 0) + 1);
    });
    return counts;
});

watch(
    () => form.target_type,
    (value) => {
        if (value !== 'user') form.user_id = '';
    },
);

function targetLabel(row) {
    if (row.target_type !== 'user') return 'Semua perangkat';
    const user = props.users.find((candidate) => candidate.id === row.target_user_id);
    return user ? user.name : `Pengguna #${row.target_user_id}`;
}

function submit() {
    form.post('/notifications', {
        preserveScroll: true,
        onSuccess: () => form.reset('title', 'body', 'user_id'),
    });
}
</script>

<template>
    <Head title="Notifikasi" />

    <AppLayout>
        <PageHeader
            title="Notifikasi"
            description="Kirim pesan ke aplikasi mobile staf. Peringatan stok menipis dan habis terkirim otomatis ke semua perangkat."
        >
            <template #actions>
                <Badge variant="secondary">{{ deviceCount }} perangkat terdaftar</Badge>
            </template>
        </PageHeader>

        <div class="mt-8 grid gap-4 lg:grid-cols-[minmax(0,26rem)_minmax(0,1fr)]">
            <Panel title="Kirim pesan" hint="Pesan langsung tampil sebagai notifikasi push di perangkat tujuan.">
                <form class="space-y-4" @submit.prevent="submit">
                    <div>
                        <Label for="notification-title" class="mb-1">Judul</Label>
                        <Input
                            id="notification-title"
                            v-model="form.title"
                            type="text"
                            maxlength="120"
                            placeholder="Promo akhir pekan"
                        />
                        <p v-if="form.errors.title" class="mt-1 text-xs text-danger">{{ form.errors.title }}</p>
                    </div>

                    <div>
                        <Label for="notification-body" class="mb-1">Isi pesan</Label>
                        <textarea
                            id="notification-body"
                            v-model="form.body"
                            class="field min-h-28"
                            maxlength="500"
                            placeholder="Tulis pesan singkat untuk staf."
                        ></textarea>
                        <p v-if="form.errors.body" class="mt-1 text-xs text-danger">{{ form.errors.body }}</p>
                    </div>

                    <div>
                        <Label for="notification-target" class="mb-1">Tujuan</Label>
                        <select id="notification-target" v-model="form.target_type" class="field">
                            <option value="all">Semua perangkat</option>
                            <option value="user">Pengguna tertentu</option>
                        </select>
                        <p v-if="form.errors.target_type" class="mt-1 text-xs text-danger">
                            {{ form.errors.target_type }}
                        </p>
                    </div>

                    <div v-if="form.target_type === 'user'">
                        <Label for="notification-user" class="mb-1">Pengguna</Label>
                        <select id="notification-user" v-model="form.user_id" class="field">
                            <option value="">Pilih pengguna</option>
                            <option v-for="user in users" :key="user.id" :value="user.id">
                                {{ user.name }} · {{ user.email }}
                                <template v-if="userDevices.get(user.id)">({{ userDevices.get(user.id) }} perangkat)</template>
                            </option>
                        </select>
                        <p v-if="form.errors.user_id" class="mt-1 text-xs text-danger">{{ form.errors.user_id }}</p>
                    </div>

                    <div class="flex justify-end border-t border-line pt-3">
                        <Button type="submit" :disabled="form.processing">
                            <Icon name="bell" :size="16" />
                            Kirim notifikasi
                        </Button>
                    </div>
                </form>
            </Panel>

            <Panel title="Riwayat notifikasi" :hint="`${notifications.total} notifikasi tersimpan.`">
                <template v-if="notifications.data.length">
                    <ul class="divide-y divide-line md:hidden">
                        <li v-for="row in notifications.data" :key="row.id" class="py-3">
                            <div class="flex items-start justify-between gap-3">
                                <p class="min-w-0 truncate text-body font-medium text-ink">{{ row.title }}</p>
                                <Badge :variant="typeVariants[row.type] ?? 'secondary'" class="shrink-0">
                                    {{ typeLabels[row.type] ?? row.type }}
                                </Badge>
                            </div>
                            <p class="mt-1 text-sm text-muted">{{ row.body }}</p>
                            <p class="mt-1 text-2xs text-muted">
                                {{ targetLabel(row) }} · {{ formatDateTime(row.created_at) }}
                            </p>
                        </li>
                    </ul>

                    <div class="hidden md:block">
                        <Table>
                            <TableHeader>
                                <TableRow class="table-head-row hover:bg-surface-2">
                                    <TableHead>Jenis</TableHead>
                                    <TableHead>Judul</TableHead>
                                    <TableHead>Tujuan</TableHead>
                                    <TableHead>Dikirim</TableHead>
                                </TableRow>
                            </TableHeader>
                            <TableBody>
                                <TableRow v-for="row in notifications.data" :key="row.id">
                                    <TableCell>
                                        <Badge :variant="typeVariants[row.type] ?? 'secondary'">
                                            {{ typeLabels[row.type] ?? row.type }}
                                        </Badge>
                                    </TableCell>
                                    <TableCell>
                                        <p class="text-body text-ink">{{ row.title }}</p>
                                        <p class="mt-0.5 max-w-xl text-xs text-muted">{{ row.body }}</p>
                                    </TableCell>
                                    <TableCell class="text-xs text-muted">{{ targetLabel(row) }}</TableCell>
                                    <TableCell class="numeric text-xs text-muted">
                                        {{ formatDateTime(row.created_at) }}
                                    </TableCell>
                                </TableRow>
                            </TableBody>
                        </Table>
                    </div>

                    <Pagination :paginator="notifications" label="notifikasi" />
                </template>

                <div v-else class="py-12 text-center">
                    <p class="text-body text-muted">Belum ada notifikasi. Kirim pesan pertama dari formulir di samping.</p>
                </div>
            </Panel>
        </div>
    </AppLayout>
</template>
