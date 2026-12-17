# Thiết lập môi trường Odoo và ERPNext tách biệt với dữ liệu giả lập cùng cách khôi phục bộ mẫu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Dựng hai môi trường thử nghiệm **Odoo** và **ERPNext** độc lập về ứng dụng, cơ sở dữ liệu, cổng truy cập, tệp đính kèm, danh tính và bản sao lưu.
2. Khóa phiên bản hệ thống và ghi cấu hình đủ để người khác tái lập lab.
3. Tạo một **bộ dữ liệu giả lập chuẩn theo nghiệp vụ**, ánh xạ riêng cho mỗi nền tảng và kiểm tra dữ liệu đầu kỳ.
4. Chạy cùng kịch bản mua hàng, nhận kho, bán hàng và xuất kho; đối chiếu số lượng, trạng thái giao dịch và bằng chứng.
5. Phân biệt **khởi tạo lại bằng dữ liệu nguồn** với **khôi phục từ bản sao lưu đầy đủ**.
6. Tạo bản sao lưu nền, phục hồi vào môi trường riêng và xác minh đủ database, tệp, cấu hình, quyền cùng khả năng chạy lại kịch bản.

Bài thuộc chương **Lab và đối chứng** của **ERP_IMPLEMENTATION**. Khi lập kế hoạch và triển khai ERP, từ lựa chọn giải pháp và khảo sát chênh lệch đến tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành, một lab có thể tái lập giúp nhóm dự án kiểm tra giải pháp bằng bằng chứng thay vì chỉ dựa vào trình diễn của nhà cung cấp.

**Phạm vi:** môi trường nghiên cứu cục bộ hoặc mạng thử nghiệm được cô lập, chỉ sử dụng dữ liệu giả lập, không kết nối dịch vụ thật. Đây không phải cấu hình vận hành production. Phiên bản phần mềm, tệp Compose, tên service và cú pháp quản trị có thể khác giữa bản phát hành; phải kiểm tra với tài liệu tương ứng và khóa phiên bản thực tế. Không mặc định các ví dụ bên dưới là phiên bản mới nhất.

## 1. Nguyên tắc đối chứng

Odoo và ERPNext có cấu trúc dữ liệu, luồng nghiệp vụ và cách quản trị hệ thống khác nhau. So sánh **kết quả nghiệp vụ từ cùng dữ kiện**, không ép hai ERP sử dụng chung database, internal ID, màn hình hoặc công cụ nhập dữ liệu.

Một bài đối chứng nhất quán cần khóa:

| Thành phần | Quy tắc |
|---|---|
| Dữ liệu đầu vào | Một bộ mã quy chiếu cho công ty, kho, khách hàng, nhà cung cấp, hàng hóa, số tồn, giá mua và giá bán. |
| Phạm vi nghiệp vụ | Cùng điểm bắt đầu, điểm kết thúc, định nghĩa trạng thái hoàn tất và các tình huống ngoại lệ. |
| Hệ thống | Ghi phiên bản, module, cấu hình kiểm soát, tồn kho, đơn vị tính và tiền tệ ở từng ERP. |
| Thứ tự công việc | Chạy đủ các bước có ý nghĩa tương đương; không bỏ phê duyệt ở một bên nhưng giữ ở bên kia nếu muốn so công sức. |
| Bằng chứng | Chứng từ, số lượng, trạng thái, lỗi, log và thời điểm được đo theo cùng cách. |
| Mốc khởi đầu | Mỗi lần thử phải bắt đầu từ **baseline** đã đối soát, không lấy database còn chứng từ của lần trước. |
| Tái lập | Có manifest, bộ dữ liệu nguồn, hướng dẫn và bản backup đã thử restore. |

**Không dùng chung một cơ sở dữ liệu giữa Odoo và ERPNext.** Odoo thường sử dụng PostgreSQL. ERPNext trên framework Frappe sử dụng cấu hình database và các dịch vụ nền theo stack được phiên bản hỗ trợ, thường có MariaDB, Redis và các worker. Hai loại backup cũng không thể thay thế cho nhau.

~~~mermaid
flowchart TB
    S["Bộ dữ liệu giả lập chuẩn\nMã và nghiệp vụ giống nhau"] --> OI["Mapping và nhập vào Odoo"]
    S --> EI["Mapping và nhập vào ERPNext"]
    subgraph O["Stack Odoo riêng"]
        OI --> OW["Ứng dụng Odoo"]
        OW --> ODB[("PostgreSQL")]
        OW --> OF["Filestore"]
    end
    subgraph E["Stack ERPNext riêng"]
        EI --> EW["Frappe / ERPNext"]
        EW --> EDB[("Database site")]
        EW --> EF["Public / private files"]
        EW --> EQ["Worker / queue / scheduler"]
    end
    ODB --> OB["Backup baseline Odoo"]
    OF --> OB
    EDB --> EB["Backup baseline ERPNext"]
    EF --> EB
    OB --> V["Restore và đối soát"]
    EB --> V
~~~

## 2. Chuẩn bị môi trường và cô lập hai stack

### 2.1. Điều kiện cần

- Máy lab có Docker Engine và **Docker Compose v2** hoạt động; trên Windows có thể dùng Docker Desktop ở chế độ Linux containers theo yêu cầu hệ thống.
- Có đủ CPU, RAM và dung lượng lưu trữ cho **đúng phiên bản và kiến trúc** của hai ERP, đặc biệt stack ERPNext gồm nhiều service; không gán một con số RAM cố định cho mọi bản.
- Có quyền tạo container, volume và cổng host; có nơi lưu backup được bảo vệ.
- Có kết nối để lấy image/phụ thuộc khi cần; sau chuẩn bị, kiểm soát các kết nối ra ngoài.
- Có người hiểu quy trình mua–kho–bán để kiểm chứng nghiệp vụ, không chỉ người vận hành Docker.

Kiểm tra công cụ:

~~~bash
docker --version
docker compose version
docker info
~~~

Chỉ tiếp tục khi Docker chạy ổn định. **Không sử dụng dữ liệu, thông tin xác thực hoặc endpoint production.**

### 2.2. Quy tắc phân tách

| Cấu phần | Odoo | ERPNext |
|---|---|---|
| Tên project Compose | **odoo-lab** | **erpnext-lab** |
| Cổng host minh họa | **127.0.0.1:8069** | **127.0.0.1:8081** |
| Lưu trữ database | Volume PostgreSQL riêng | Volume database/site riêng |
| Lưu trữ tệp | Filestore của Odoo | Public/private files của Frappe |
| Dịch vụ phụ | Theo cấu hình Odoo | Theo stack Frappe: queue, worker, scheduler, Redis... |
| Tài khoản | Quản trị và người dùng riêng của lab | Quản trị và người dùng riêng của lab |
| Backup | Mốc và thư mục Odoo riêng | Mốc và thư mục ERPNext riêng |
| Mạng Compose | Mạng tự tạo theo project | Mạng tự tạo theo project khác |

Compose theo tên project khác nhau thường cấp mạng và tên volume tách biệt, nhưng cần **kiểm tra cấu hình thực tế**, nhất là khi mẫu dùng external network, external volume hoặc reverse proxy chung. Không chỉ đổi cổng mà vẫn dùng chung một volume.

Nên chỉ bind web lên **127.0.0.1** khi lab chỉ cần máy cục bộ. Kiểm tra cả frontend ERPNext vì mẫu Compose ban đầu có thể công bố cổng khác. Vô hiệu hóa hoặc giả lập email, webhook, SMS, ngân hàng, thanh toán, hóa đơn điện tử, vận chuyển và các tích hợp thật. Không để scheduler tự phát sinh hành động sang hệ thống ngoài.

### 2.3. Khóa phiên bản trước khi nhập dữ liệu

Ghi vào manifest:

1. Phiên bản Odoo, Frappe/ERPNext, app/module cài thêm và phiên bản database.
2. Image tag cùng **digest bất biến** nếu có; commit/tag của repo chứa Compose và các override.
3. Tên project, database/site, cổng, mạng, volume, đường dẫn backup.
4. Locale, múi giờ, tiền tệ, đơn vị tính, chính sách tồn kho và định giá.
5. Phiên bản bộ dữ liệu và mã kịch bản.
6. Quy tắc quyền người dùng, cấu hình tích hợp và tài khoản lab.
7. Ngày tạo snapshot, người xác nhận và checksum tệp backup.

**Không tự nâng version image giữa lúc chốt baseline và thử restore.** Cùng nhãn image tag không phải lúc nào cũng bảo đảm nội dung image không đổi; pin digest là lựa chọn phù hợp khi cần tính tái lập cao.

## 3. Cấu trúc thư mục lab đề xuất

Cấu trúc minh họa dưới đây giúp tổ chức tài sản; bài học này không yêu cầu tạo các tệp bên ngoài hai tệp được giao:

~~~text
erp-comparison-lab/
  manifest.yml                 # Phiên bản và các mã mốc
  scenario.md                  # Kịch bản, điều kiện, kết quả mong đợi
  data/
    canonical/                 # Dữ liệu nghiệp vụ chung
      items.csv
      parties.csv
      opening-stock.csv
    odoo/                      # File đã mapping cho import Odoo
    erpnext/                   # File đã mapping cho import ERPNext
  odoo/
    compose.yml
    .env                       # Bí mật riêng; không commit
  erpnext/
    ...                        # Stack và override đã khóa commit
  backups/
    odoo/baseline/
    erpnext/baseline/
  evidence/
    setup/
    seed/
    scenario/
    restore/
~~~

Mọi giá trị nhạy cảm trong file .env, site configuration và tệp sao lưu phải được bảo vệ, không đưa vào báo cáo/hệ thống quản lý mã công khai. Bộ dữ liệu canonical định nghĩa **nghiệp vụ**, không phải schema nhập thẳng được bảo đảm của cả hai ERP.

## 4. Dựng Odoo với PostgreSQL riêng

### 4.1. Compose minh họa

Ví dụ sử dụng **odoo:18.0** và **postgres:16** để giải thích thành phần, **không tuyên bố là bản mới nhất hoặc bảo đảm cho mọi host**. Người thực hành phải xác nhận tính tương thích trên phiên bản chọn rồi khóa image/digest cho đợt lab.

Trong thư mục riêng dành cho Odoo, ví dụ compose.yml:

~~~yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_DB: postgres
      POSTGRES_USER: odoo
      POSTGRES_PASSWORD: ${ODOO_DB_PASSWORD}
    volumes:
      - odoo_pgdata:/var/lib/postgresql/data

  web:
    image: odoo:18.0
    depends_on:
      - db
    environment:
      HOST: db
      USER: odoo
      PASSWORD: ${ODOO_DB_PASSWORD}
    ports:
      - "127.0.0.1:8069:8069"
    volumes:
      - odoo_filestore:/var/lib/odoo

volumes:
  odoo_pgdata:
  odoo_filestore:
~~~

Cấp ODOO_DB_PASSWORD qua môi trường hoặc file .env **không commit**. Đây là mật khẩu PostgreSQL riêng của lab; **master password dùng quản lý database Odoo** có cơ chế và mục đích khác, cần cấu hình theo phiên bản trước khi khởi tạo/khôi phục.

Chạy trong thư mục chứa tệp Compose:

~~~bash
docker compose -p odoo-lab -f compose.yml config
docker compose -p odoo-lab -f compose.yml up -d
docker compose -p odoo-lab -f compose.yml ps
docker compose -p odoo-lab -f compose.yml logs --tail=100 web
~~~

Lệnh config có thể in giá trị biến đã thay thế, nên không dán output chứa bí mật vào tài liệu chia sẻ. depends_on dạng đơn giản chỉ xác định thứ tự khởi động, **không đảm bảo PostgreSQL đã sẵn sàng**; nếu kết nối thất bại lúc đầu, kiểm tra sức khỏe DB và log.

### 4.2. Khởi tạo ứng dụng

1. Mở **http://127.0.0.1:8069** khi ứng dụng đã sẵn sàng.
2. Tạo database **odoo_lab** thông qua giao diện/cơ chế được phiên bản hỗ trợ.
3. Tạo tài khoản lab, chọn múi giờ và tiền tệ phù hợp; không dùng tài khoản doanh nghiệp.
4. Tránh nạp bộ demo tự động nếu muốn chỉ có bộ mẫu do nhóm quản lý.
5. Cài module cần cho mua hàng, bán hàng, tồn kho và các chức năng nền phụ thuộc. Ghi phiên bản module và cấu hình chính.
6. Kiểm tra được tạo/đọc bản ghi thử; sau đó loại bỏ bản ghi thử hoặc quay lại mốc sạch trước khi nạp canonical data.
7. Xác nhận volume PostgreSQL và vùng **/var/lib/odoo** được giữ qua lần khởi động lại thông thường.

**Cần hiểu filestore:** Odoo lưu dữ liệu trong PostgreSQL và nhiều tệp đính kèm trong filestore liên quan đến database. **Chỉ sao lưu PostgreSQL** có thể khôi phục được số lượng tồn nhưng mất ảnh/chứng từ đính kèm. Backup chuẩn phải tính cả DB và filestore ở mốc nhất quán.

## 5. Dựng ERPNext trên stack Frappe riêng

### 5.1. Dùng mẫu Compose tương thích phiên bản

Stack ERPNext/Frappe thường gồm ứng dụng backend, frontend, database, các worker, scheduler và Redis. Tên service và tệp mẫu thay đổi theo bản, nên **không tự suy đoán tên file hoặc lệnh tạo site**.

Một nguồn tham khảo kiến trúc/Compose là repository **frappe_docker**: https://github.com/frappe/frappe_docker . Cần chọn đúng bản Frappe/ERPNext, khóa commit và đọc hướng dẫn của commit đó trước khi chạy.

Quy trình:

1. Chọn và ghi phiên bản **Frappe + ERPNext + ứng dụng bổ sung** tương thích nhau.
2. Ghi commit của bộ Compose, file được hỗ trợ cho lab và biến môi trường bắt buộc.
3. Đặt tên Compose project **erpnext-lab**; xác nhận không dùng mạng, DB volume hay site data của Odoo.
4. Cấu hình frontend bind lên **127.0.0.1:8081** hoặc cổng riêng khác; kiểm tra Host header/site routing nếu dùng nhiều site.
5. Khởi tạo một site riêng, chẳng hạn **erpnext.lab.test**, và cài ERPNext nếu stack chưa cài sẵn.
6. Thiết lập công ty, tài khoản và module giống phạm vi kịch bản Odoo.
7. Kiểm tra kết nối tới site, hoạt động của worker/queue/scheduler và khả năng lưu tệp, không chỉ kiểm tra trang login.

Các lệnh **khuôn mẫu** sau có placeholder cần thay bằng dữ kiện đã xác minh:

~~~bash
git clone https://github.com/frappe/frappe_docker.git erpnext-lab
cd erpnext-lab
git checkout <COMMIT_DA_XAC_MINH>

docker compose -p erpnext-lab -f <COMPOSE_FILE_TUONG_THICH> config
docker compose -p erpnext-lab -f <COMPOSE_FILE_TUONG_THICH> up -d
docker compose -p erpnext-lab -f <COMPOSE_FILE_TUONG_THICH> ps
~~~

**Không thể chạy nguyên văn** chuỗi lệnh khi chưa thay placeholder, chuẩn bị cấu hình và khởi tạo site. Việc override port, tên service chứa Bench và phương pháp tạo site phải tuân thủ bộ Compose/version đã pin.

### 5.2. Kiểm tra stack ERPNext

| Điều kiểm tra | Bằng chứng đạt |
|---|---|
| Web/site | Mở đúng site bằng domain/Host header đã cấu hình; không nhầm Odoo. |
| Database | Tạo và đọc được bản ghi của site, không lỗi kết nối. |
| Worker/queue | Một tác vụ thử được xử lý, không lỗi hàng đợi kéo dài. |
| Scheduler | Trạng thái lịch tác vụ phù hợp cấu hình lab, không chạy tác vụ ngoài ý muốn. |
| File | Gắn tệp giả lập và mở lại với quyền phù hợp. |
| Quyền | Người có quyền và không có quyền được kiểm thử riêng. |
| Lưu trữ | Xác định vị trí DB site, public files, private files và cấu hình site. |

**Site configuration** có thể chứa mật khẩu/khóa mã hóa. Một số dữ liệu được mã hóa cần khóa tương ứng khi phục hồi; không chia sẻ nguyên site_config.json vào kho công khai. Chỉ lưu tham chiếu tới nơi quản lý bí mật có kiểm soát.

## 6. Thiết kế bộ dữ liệu giả lập chuẩn

### 6.1. Giả định nghiệp vụ

Toàn bộ các tên và số trong bài **là dữ liệu giả lập**:

- Công ty: **Công ty Mô phỏng An Phát**, mã quy chiếu **AP-DEMO**.
- Tiền tệ: **VND**; đơn vị tính: **cái** (ánh xạ sang UOM thích hợp ở mỗi ERP).
- **Không tính thuế, chiết khấu hay phí vận chuyển** trong số liệu đối chứng.
- Kho: **WH-MAIN – Kho Trung tâm**, **WH-BRANCH – Kho Chi nhánh**.
- Khách hàng: **KH-001 – Khách Demo 1**.
- Nhà cung cấp: **NCC-001 – Nhà cung cấp Demo 1**.
- Hai mã hàng quản lý tồn: **SP-001** và **SP-002**.
- Tất cả nhập/xuất trong kịch bản được thực hiện tại **WH-MAIN**.
- Không bật luồng gửi email, thanh toán hay phát hành chứng từ ra hệ thống thật.

Mô tả hàng hóa trong **items.csv** trung gian:

~~~csv
item_code,item_name,uom,purchase_price_vnd,sale_price_vnd
SP-001,Bo linh kien A,cai,120000,180000
SP-002,Bo linh kien B,cai,70000,110000
~~~

Số tồn đầu kỳ trong **opening-stock.csv**:

~~~csv
item_code,warehouse_code,opening_qty
SP-001,WH-MAIN,50
SP-002,WH-MAIN,20
SP-001,WH-BRANCH,0
SP-002,WH-BRANCH,0
~~~

Danh sách đối tác trong **parties.csv**:

~~~csv
party_type,party_code,party_name
customer,KH-001,Khach Demo 1
supplier,NCC-001,Nha cung cap Demo 1
~~~

Tên không dấu trong CSV chỉ giúp minh họa tệp dữ liệu; phần mềm có thể hiển thị tên tiếng Việt. Các trường CSV **không được coi là cột import chính thức** của hai ERP. Cần ánh xạ qua mẫu import hoặc API được **đúng phiên bản** hỗ trợ.

### 6.2. Quy tắc mapping

| Thực thể chuẩn | Odoo | ERPNext | Phép kiểm |
|---|---|---|---|
| Công ty AP-DEMO | Company theo cấu hình hệ thống | Company theo cấu hình site | Gắn đúng công ty cho toàn bộ chứng từ. |
| SP-001/SP-002 | Sản phẩm và mã tham chiếu nội bộ theo module đã chọn | Item Code/Item theo cấu hình | Mỗi mã quy chiếu có đúng một hàng tồn. |
| WH-MAIN/WH-BRANCH | Kho và địa điểm tồn được thiết lập phù hợp | Warehouse theo Company/site | Không nhầm kho logic với vị trí kỹ thuật. |
| KH-001 | Khách hàng/đối tác có vai trò bán hàng | Customer | Mã và tên quy chiếu không bị trùng. |
| NCC-001 | Nhà cung cấp/đối tác có vai trò mua hàng | Supplier | Mã và tên quy chiếu đúng. |
| Tồn 50/20 | Inventory adjustment hoặc cơ chế tồn đầu kỳ được phiên bản hỗ trợ | Stock Reconciliation hoặc cơ chế tồn đầu kỳ được hỗ trợ | Đối soát theo mặt hàng × kho sau khi nghiệp vụ hoàn tất. |

**Không đối chiếu khóa chính nội bộ** của Odoo với ERPNext. Dùng mã quy chiếu và bảng mapping. Ghi trường bắt buộc mà từng sản phẩm yêu cầu (nhóm hàng, UOM, loại sản phẩm, tài khoản...) trước khi nạp. Không thử import lặp nhiều lần lên cùng database chưa reset nếu chưa kiểm soát trùng mã.

### 6.3. Thứ tự seed

1. Tạo Company, tiền tệ, múi giờ, module và thiết lập nghiệp vụ trong phạm vi thử.
2. Tạo UOM, nhóm hàng, kho, bảng giá và các danh mục nền bắt buộc.
3. Nạp khách hàng/nhà cung cấp và hai mặt hàng theo mã quy chiếu.
4. Tạo tồn đầu kỳ vào **WH-MAIN** (50/20) và **WH-BRANCH** (0/0) bằng thao tác tồn kho hợp lệ.
5. Thiết lập người dùng và quyền cho vai trò mua hàng, kho, bán hàng và quản trị lab.
6. Kiểm tra không còn bản ghi thử hoặc chứng từ giao dịch của kịch bản.
7. Đối soát bộ dữ liệu nền; sửa sai trước khi đóng băng baseline.

Một môi trường có thể tự tạo những bản ghi mặc định khi cài module. Vì vậy, khi kiểm số lượng, phải dùng **phạm vi mã quy chiếu của bài học**, không khẳng định tổng bảng Item/Product chỉ có đúng hai hàng.

### 6.4. Checklist trước khi backup baseline

| Kiểm tra | Kết quả mong đợi ở mỗi ERP |
|---|---|
| Công ty | Có AP-DEMO được dùng cho kịch bản. |
| Hàng hóa | Có SP-001 và SP-002, mã không trùng. |
| Kho | Hai kho quy chiếu được ánh xạ đúng. |
| Tồn WH-MAIN | SP-001 = **50 cái**, SP-002 = **20 cái**. |
| Tồn WH-BRANCH | Mỗi mặt hàng = **0 cái**. |
| Đối tác | Có KH-001 và NCC-001. |
| Giá tham chiếu | SP-001 mua 120.000/bán 180.000; SP-002 mua 70.000/bán 110.000 VND. |
| Trạng thái giao dịch | Chưa có đơn hoặc phiếu thuộc kịch bản sẽ chạy. |
| Tích hợp ngoài | Không phát sinh sự kiện ra hệ thống thật. |

Cần thống nhất kiểm tra **on-hand quantity theo kho**, phân biệt với available/forecasted quantity nếu ERP có giữ hàng hoặc đơn đang chờ. Nếu cấu hình kế toán, phương pháp định giá hoặc chính sách thuế khác, ghi rõ và không dùng bút toán để kết luận tương đương khi thiếu điều kiện so sánh.

## 7. Chạy cùng kịch bản trên hai ERP

### 7.1. Kịch bản nghiệp vụ

Sau khi tạo **mốc baseline sạch**, thực hiện tuần tự ở từng ERP:

1. Tạo đơn mua từ NCC-001: **30 cái SP-001**, đơn giá **120.000 VND**; **20 cái SP-002**, đơn giá **70.000 VND**.
2. Thực hiện bước nhận hàng và xác nhận đã **nhập tồn vào WH-MAIN**.
3. Tạo đơn bán cho KH-001: **12 cái SP-001**, đơn giá **180.000 VND**; **5 cái SP-002**, đơn giá **110.000 VND**.
4. Thực hiện bước giao/xuất hàng và xác nhận **trừ tồn WH-MAIN**.
5. Ghi bằng chứng đơn mua/nhận kho/đơn bán/giao hàng, liên kết chứng từ, thời gian và các thao tác xử lý.
6. Thử một ngoại lệ riêng, ví dụ thiếu mã hàng hoặc người không có quyền duyệt; đánh giá thông báo, trạng thái và quyền mà không phá dữ liệu nền.
7. Nếu làm thêm hóa đơn/công nợ, xác định tiêu chí kế toán riêng; phép so tồn kho không cần giả định hai ERP phát sinh bút toán giống nhau.

### 7.2. Kết quả toán học dùng để đối chiếu

| Hạng mục | Phép tính | Kết quả |
|---|---|---:|
| Giá trị mua SP-001 | 30 × 120.000 | 3.600.000 VND |
| Giá trị mua SP-002 | 20 × 70.000 | 1.400.000 VND |
| **Tổng mua tham chiếu** | 3.600.000 + 1.400.000 | **5.000.000 VND** |
| Giá trị bán SP-001 | 12 × 180.000 | 2.160.000 VND |
| Giá trị bán SP-002 | 5 × 110.000 | 550.000 VND |
| **Tổng bán tham chiếu** | 2.160.000 + 550.000 | **2.710.000 VND** |
| Tồn cuối SP-001 tại WH-MAIN | 50 + 30 − 12 | **68 cái** |
| Tồn cuối SP-002 tại WH-MAIN | 20 + 20 − 5 | **35 cái** |
| Tồn cuối WH-BRANCH | Không có nhập/xuất | **0 cái/mặt hàng** |

Tổng mua và tổng bán ở đây là **giá trị theo kịch bản trước thuế/phí/chiết khấu**, không tự động là số dư kế toán khi hóa đơn chưa ghi nhận. Nếu sản phẩm sử dụng luồng có trạng thái nháp, chờ duyệt, nhận một phần hoặc giao một phần, chỉ kiểm số lượng sau **bước nghiệp vụ hoàn tất** đã được thống nhất.

Không so “độ nhanh” bằng số lần nhấp khi Odoo được cấu hình bỏ qua một kiểm soát còn ERPNext phải thực hiện. Khi cần đo thời gian, ghi rõ phạm vi thao tác và số lượt thử.

## 8. Phân biệt hai cách đưa lab về mốc mẫu

### Cách A: seed lại từ dữ liệu chuẩn

Tạo database/site mới, cấu hình module và import canonical data thông qua mapping phù hợp. Cách này kiểm tra **khả năng tái tạo dữ liệu nghiệp vụ**, nhưng không bảo đảm phục hồi ID nội bộ, lịch sử workflow, quyền, file đính kèm, log hay mọi cấu hình.

### Cách B: restore từ bản sao lưu baseline

Dùng bản sao lưu chốt sau khi seed và trước khi thực hiện giao dịch thử. Phục hồi **DB và những thành phần tệp/cấu hình cần thiết**, đúng phiên bản ứng dụng. Cách này nhằm quay về **trạng thái mốc đã lưu**, sau đó kiểm chứng bằng số liệu và khả năng sử dụng.

**Không xem việc nhập lại CSV vào DB đã chứa giao dịch là restore.** Tồn kho có thể bằng đúng số nhưng chứng từ cũ, quan hệ dữ liệu hoặc lịch sử vẫn còn. Chỉ xác nhận baseline khi các thành phần thuộc phạm vi snapshot được đối soát.

## 9. Backup và khôi phục baseline Odoo

### 9.1. Tạo backup

Sau khi danh mục, quyền và tồn đầu kỳ đạt, chưa chạy mục 7:

1. Chốt mã mốc **ODOO-BASE-001**, tên database, phiên bản Odoo/PostgreSQL, module và thời điểm.
2. Lưu kết quả đối soát và danh sách file đính kèm thử đã có trong baseline.
3. Nếu **Database Manager** của Odoo được bật và người quản trị có quyền, dùng chức năng **Backup** theo cách phiên bản hỗ trợ, chọn hình thức chứa cả **database và filestore**.
4. Nếu môi trường tắt Database Manager, dùng quy trình backup do quản trị viên hỗ trợ; một phương án thủ công phải kết hợp **PostgreSQL dump với bản sao filestore tương ứng** tại mốc nhất quán.
5. Kiểm tra bản sao lưu có đầy đủ những thành phần đã khai báo; ghi đường dẫn, kích thước, checksum và nơi lưu an toàn.

**Lưu ý:** có một file ZIP không chứng minh đã bao gồm tệp đính kèm. Phải xác minh nội dung backup hoặc thử phục hồi. Nếu sao chép DB và filestore theo hai thời điểm không nhất quán, có thể phát sinh liên kết hỏng.

### 9.2. Thử restore

Không ghi đè trực tiếp database nguồn muốn giữ. Phục hồi dưới **tên database thử riêng** hoặc trong một stack kiểm chứng có phiên bản tương thích:

1. Xác minh backup, checksum và database đích; đảm bảo đúng môi trường lab.
2. Dùng chức năng **Restore** hoặc quy trình restore tương ứng, bao gồm DB và filestore.
3. Trước khi bật tác vụ nền, vô hiệu hóa tích hợp/email/webhook ngoài phạm vi lab nếu snapshot chứa cấu hình cũ.
4. Đăng nhập, kiểm tra Company, hàng hóa, hai kho, khách hàng/nhà cung cấp và quyền lab.
5. Xác nhận WH-MAIN về **50/20**, WH-BRANCH về **0/0** và không còn chứng từ của lần chạy sau baseline.
6. Mở file đính kèm có trong baseline với đúng quyền.
7. Chạy lại kịch bản để xác nhận kết quả **68/35** và ghi bằng chứng phục hồi.

**Restore PASS** khi dữ liệu, tệp và chức năng cần thiết đã được thử; chỉ thấy database trong danh sách chưa đủ.

## 10. Backup và khôi phục baseline ERPNext

### 10.1. Thành phần backup

Với môi trường Frappe/ERPNext, cần nắm đủ:

- **Database dump** của đúng site.
- **Public files và private files** nếu bộ dữ liệu có tệp, ảnh hoặc chứng từ đính kèm.
- **Site configuration/secret liên quan** cần để phục hồi và sử dụng dữ liệu mã hóa, thông tin dịch vụ và tên site.
- **Phiên bản Frappe/ERPNext, custom app và phụ thuộc** tương thích; database backup không tự mang theo toàn bộ mã ứng dụng.
- **Stack configuration** và các dịch vụ phụ như worker/scheduler/queue, nếu việc tái lập cần đến chúng.

Không đưa khóa mã hóa, mật khẩu hoặc nguyên tệp chứa secrets lên kho tài liệu công khai.

### 10.2. Sao lưu bằng Bench

Trong môi trường Bench có hỗ trợ lệnh tương ứng, cú pháp phổ biến để sao lưu site cùng file:

~~~bash
bench --site <SITE_NAME> backup --with-files
~~~

Cần chạy lệnh trong **môi trường/container có Bench** của stack đã pin. Tên container/service, site và đường dẫn backup phụ thuộc phiên bản Compose. Kiểm tra lệnh của chính phiên bản đang dùng:

~~~bash
bench --version
bench backup --help
bench restore --help
~~~

Ghi mã **ERPNEXT-BASE-001**, danh sách file DB/public/private được tạo, checksum, phiên bản ứng dụng, tên site, cách khôi phục cấu hình cần thiết và kết quả đối soát trước sao lưu.

### 10.3. Restore sang site/stack thử riêng

Restore có thể **thay thế dữ liệu ở site đích**. Chỉ thực hiện khi đã xác minh đích là môi trường thử được phép ghi và có phiên bản ứng dụng tương thích.

Một **khuôn lệnh minh họa** trên những bản Bench có hỗ trợ các tùy chọn sau:

~~~bash
bench --site <RESTORE_SITE> restore <DATABASE_BACKUP_FILE> \
  --with-public-files <PUBLIC_FILES_ARCHIVE> \
  --with-private-files <PRIVATE_FILES_ARCHIVE>
~~~

Đây **không phải lệnh chạy nguyên văn**: phải thay placeholder, đối chiếu cú pháp với **bench restore --help**, chuẩn bị xác thực và kiểm tra phiên bản. Cú pháp xuống dòng bằng dấu gạch chéo ngược thuộc shell Unix; nếu dùng PowerShell thì viết trên một dòng hoặc ngắt dòng theo cú pháp của PowerShell.

Quy trình:

1. Chuẩn bị site/stack khôi phục độc lập có Frappe, ERPNext và custom app đúng phiên bản tương thích.
2. Kiểm tra bộ backup đúng site, đúng một mốc và toàn bộ checksum.
3. Cấp cấu hình/khóa mã hóa cần thiết qua kênh an toàn; **không sao chép secrets vào báo cáo**.
4. Ngăn scheduler và tích hợp ngoài tạo side effect trước khi phục hồi, nhất là khi dữ liệu có endpoint/email.
5. Chạy restore theo tài liệu; chỉ migrate, rebuild hoặc làm lại index nếu quy trình của bản đó yêu cầu và đã xét tương thích.
6. Kiểm tra DB, worker/queue, quyền file, file public/private và chức năng sử dụng dữ liệu mã hóa nếu áp dụng.
7. Đối soát baseline **50/20**, kho nhánh **0/0**, không còn chứng từ thử; mở một file thuộc snapshot bằng đúng role.
8. Chạy lại kịch bản và ghi kết quả **68/35** để chứng minh khả năng tái thử.

**Restore FAIL** nếu DB khôi phục nhưng file đính kèm mất, không giải mã được thông tin cần thiết, tác vụ nền gặp lỗi hoặc hệ thống vô tình sử dụng dịch vụ thật.

## 11. Manifest và hồ sơ tái lập

Mỗi nền tảng có **bản backup riêng** nhưng cùng một dataset ID. Cấu trúc manifest minh họa (các placeholder phải được thay bằng giá trị có thật):

~~~yaml
lab_id: erp-comparison-demo
dataset_id: AP-DEMO-001
currency: VND
timezone: Asia/Ho_Chi_Minh
tax_assumption: excluded_for_lab

opening_stock:
  WH-MAIN:
    SP-001: 50
    SP-002: 20
  WH-BRANCH:
    SP-001: 0
    SP-002: 0

scenario_expected:
  purchase_total_vnd: 5000000
  sale_total_vnd: 2710000
  ending_stock_wh_main:
    SP-001: 68
    SP-002: 35

odoo:
  project: odoo-lab
  database: odoo_lab
  baseline_id: ODOO-BASE-001
  version: DA_XAC_MINH
  image_digest: GHI_THEO_IMAGE_DA_DUNG
  backup_file: DUONG_DAN_THUC_TE
  checksum_sha256: HASH_THUC_TE

erpnext:
  project: erpnext-lab
  site: erpnext.lab.test
  baseline_id: ERPNEXT-BASE-001
  version: DA_XAC_MINH
  compose_commit: COMMIT_THUC_TE
  backup_files: [DB_FILE, PUBLIC_FILES, PRIVATE_FILES]
  checksums_sha256: GHI_HASH_TUNG_FILE
~~~

Manifest không nên chứa mật khẩu hoặc token. Người thực hành cần ghi **checksum đã tính từ file thực tế**, không ghi giá trị giả. Có thể lập thêm checksum cho canonical CSV và tệp mapping để biết lần thử nào dùng cùng bộ dữ liệu.

## 12. Chu trình thực hành chuẩn

~~~mermaid
flowchart LR
    A["Khóa phiên bản"] --> B["Tạo hai stack độc lập"]
    B --> C["Seed cùng bộ giả lập"]
    C --> D{"Đối soát baseline?"}
    D -- "Chưa đạt" --> C
    D -- "Đạt" --> E["Sao lưu baseline từng ERP"]
    E --> F["Chạy kịch bản chung"]
    F --> G["Thu bằng chứng"]
    G --> H["Restore vào đích riêng"]
    H --> I{"Kiểm tra restore?"}
    I -- "Chưa đạt" --> J["Tìm thành phần thiếu / sai version"]
    J --> H
    I -- "Đạt" --> K["Chạy lại kịch bản"]
    K --> L["So kết quả và bàn giao"]
~~~

Quy trình cụ thể:

1. **Vòng dựng:** kiểm tra image, môi trường, port, site/DB và dịch vụ nền.
2. **Vòng seed:** nhập canonical theo mapping, kiểm tra số lượng đầu kỳ và quyền.
3. **Vòng đóng băng:** tạo bản sao lưu **trước khi chạy giao dịch**, lưu checksum và bằng chứng.
4. **Vòng kịch bản:** chạy mua/nhận và bán/giao, kiểm tra chứng từ và 68/35.
5. **Vòng restore:** khôi phục vào đích độc lập, kiểm tra quay về 50/20 và các file thuộc baseline.
6. **Vòng tái thử:** chạy lại cùng kịch bản, đối chiếu kết quả.
7. **Vòng tổng hợp:** ghi số bước, lỗi, khác biệt chức năng, giới hạn phép so sánh và các vấn đề phải kiểm tra tiếp.

Không dùng **docker compose down -v** để “reset” khi chưa biết chính xác những volume sẽ bị xóa và chưa kiểm chứng backup. Thao tác này có thể phá dữ liệu của project. **Khởi động lại container không tương đương phục hồi baseline**.

## 13. Bảng đối soát trước, sau và sau khôi phục

| Hạng mục | Baseline mỗi ERP | Sau kịch bản | Sau restore baseline |
|---|---:|---:|---:|
| SP-001 ở WH-MAIN | 50 | 68 | **50** |
| SP-002 ở WH-MAIN | 20 | 35 | **20** |
| SP-001 ở WH-BRANCH | 0 | 0 | **0** |
| SP-002 ở WH-BRANCH | 0 | 0 | **0** |
| Tổng mua của kịch bản | 0 | 5.000.000 VND | **0** |
| Tổng bán của kịch bản | 0 | 2.710.000 VND | **0** |
| Chứng từ của kịch bản | Chưa có | Có và đúng liên kết | **Không còn** |
| File đã có trước baseline | Mở được | Mở được | **Mở được** |
| Vai trò và cấu hình lab | Đúng bộ chuẩn | Đúng bộ chuẩn | **Đúng mốc baseline** |

“0” ở dòng giá trị mua/bán baseline nghĩa là **chưa có giao dịch thuộc chính kịch bản**, không có nghĩa toàn database không tồn tại chứng từ mặc định của hệ thống. Khi đối soát, dùng số liệu cùng thời điểm, trạng thái hoàn tất, kho, UOM và mã quy chiếu.

Phép kiểm tra tự động có thể được triển khai riêng qua API/query được **từng ERP** hỗ trợ. Mã giả:

~~~text
assert(stock_on_hand("SP-001","WH-MAIN") == 50)  # baseline
assert(stock_on_hand("SP-002","WH-MAIN") == 20)  # baseline
assert(stock_on_hand("SP-001","WH-BRANCH") == 0)
assert(stock_on_hand("SP-002","WH-BRANCH") == 0)
assert(count_scenario_documents("AP-DEMO-001") == 0)
assert(can_open_baseline_attachment_with_expected_role())
~~~

Mã trên **không phải API dùng chung chạy trực tiếp trên Odoo và ERPNext**. Không cấp quyền quản trị rộng cho script chỉ để đọc được kết quả. Nếu báo cáo ERP thể hiện available khác on-hand vì có đơn giữ hàng, phải giải thích rõ thay vì sửa dữ liệu cho bằng một con số.

## 14. Xử lý lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Cổng web bị xung đột | Địa chỉ bind của frontend hai stack, cấu hình đã render và project name. |
| Odoo báo lỗi DB | Database chưa sẵn sàng, thông số kết nối, quyền hoặc master password theo phiên bản. |
| ERPNext mở giao diện nhưng job không chạy | Redis, worker, scheduler, tên site và cấu hình queue; xem log service đúng phiên bản. |
| Dữ liệu khác nhau sau seed | Demo data lẫn vào, mapping sai UOM/kho, import lặp hoặc cấu hình module khác. |
| Tồn cuối không đúng 68/35 | Nhận/giao chưa hoàn tất, chọn sai kho, chứng từ trùng, giao một phần hoặc tồn bị giữ. |
| Odoo restore mất ảnh/file | Bản backup thiếu filestore hoặc filestore không khớp database. |
| ERPNext restore mất file | Chưa có public/private files, sai quyền hoặc thiếu file ngoài DB. |
| ERPNext không đọc được dữ liệu mã hóa | Thiếu/mất khóa mã hóa phù hợp hoặc cấu hình site không đúng. |
| Restore có lỗi schema | Phiên bản Frappe/ERPNext, custom app và schema không tương thích snapshot. |
| Restore làm phát sinh tác vụ ra ngoài | Scheduler, email, API hoặc webhook trong bản khôi phục chưa được cô lập. |
| Thử lại tạo trùng chứng từ | Chưa thực sự quay về baseline hoặc seed/import lặp trên dữ liệu cũ. |

Khi xử lý, **không xóa toàn bộ volume của host** hoặc reset nhầm database có dữ liệu cần giữ. Xác minh đích thao tác là lab đúng project/site, sao lưu trước và ghi rõ kết quả.

## 15. Tiêu chí nghiệm thu lab

| Mã | Điều kiện đạt | Bằng chứng |
|---|---|---|
| **L-01** | Hai stack độc lập, không dùng chung database/volume, không xung đột cổng | Project, service, network, port và volume. |
| **L-02** | Version và cấu hình được khóa | Manifest, image/digest, commit Compose, module. |
| **L-03** | Dữ liệu giả lập được nhập và đối soát | Canonical CSV, mapping, tồn 50/20, kho nhánh 0/0. |
| **L-04** | Kịch bản chung chạy đủ các bước nghiệp vụ | Chứng từ và tồn cuối 68/35, tổng tham chiếu 5.000.000/2.710.000 VND. |
| **L-05** | Backup baseline riêng từng ERP đầy đủ các thành phần cần thiết | Mã mốc, tệp, checksum và kiểm tra nội dung. |
| **L-06** | Restore thực hiện thành công trong môi trường kiểm chứng riêng | Tồn trở về 50/20, file mở được, quyền và cấu hình hợp lệ. |
| **L-07** | Tái thử kịch bản sau restore có kết quả tương ứng | Bảng đối chiếu hai lần chạy. |
| **L-08** | Không tiếp xúc hệ thống thật, bí mật được bảo vệ | Kết quả kiểm tra kết nối, quyền, thông báo, secrets. |
| **L-09** | Có thể bàn giao và tái lập lab | Hướng dẫn, manifest, ảnh/log đã che dữ liệu nhạy cảm, sai khác đã ghi. |

Không đánh dấu L-06 đạt chỉ vì đã tạo backup hoặc container phục hồi có trạng thái “running”. **Cần dùng được hệ thống và kiểm chứng dữ liệu, file, quyền, trạng thái**. Bài lab nhỏ giúp so sánh tính năng và quy trình; **chưa đủ** kết luận về hiệu năng lớn, chi phí vòng đời, bảo mật production hay đáp ứng pháp lý.

## 16. Bài tập thực hành: phát hiện restore thiếu thành phần

### Đề bài

Nhóm triển khai đã nạp bộ **AP-DEMO-001** và tạo baseline. Sau khi chạy kịch bản, cả Odoo và ERPNext có tồn cuối WH-MAIN là **68 SP-001** và **35 SP-002**.

Nhóm phục hồi:

- **Odoo:** chỉ restore bản dump PostgreSQL, **không** khôi phục filestore. Tồn quay về 50/20, nhưng một tệp ảnh hàng hóa có trước mốc baseline không mở được.
- **ERPNext:** restore database và public files, **thiếu private files**. Tồn quay về 50/20, nhưng một tệp đính kèm riêng tư đã có ở baseline không mở được.
- Nhóm muốn đánh dấu cả hai restore PASS vì đã đăng nhập và thấy số lượng tồn đúng.

**Yêu cầu:**

1. Hai bản restore có đạt điều kiện L-06 không? Vì sao?
2. Những thành phần nào còn thiếu và cần kiểm chứng gì trước khi đóng biên bản?
3. Có thể thay restore bằng cách seed lại từ CSV để chạy một bài kiểm tra tồn kho hẹp không? Vì sao việc đó không tương đương restore?
4. Sau khi khắc phục, số tồn mong đợi tại **baseline** và sau **tái chạy kịch bản** là bao nhiêu?

### Tự đối chiếu

1. **Cả hai chưa đạt L-06.** Số tồn đúng không chứng minh thành phần tệp trong snapshot đã được khôi phục; đăng nhập thành công cũng chưa bảo đảm toàn bộ quyền, cấu hình và job cần thiết hoạt động.
2. Odoo cần **filestore tương ứng đúng bản dump database** hoặc backup toàn vẹn chứa DB và tệp; kiểm tra ảnh đính kèm. ERPNext cần **private files cùng mốc**, đồng thời kiểm tra public files, site configuration/khóa nếu dùng mã hóa, quyền và các worker cần thiết.
3. Có thể **seed lại vào database/site sạch** để tái tạo dữ liệu nghiệp vụ cho thử nghiệm hẹp, nếu mapping và cấu hình được xác nhận. Seed lại **không phục hồi chính xác** ID nội bộ, lịch sử chứng từ, file, quyền, workflow và những cấu hình có thể đã tồn tại trong snapshot.
4. Khi restore baseline: **SP-001 = 50**, **SP-002 = 20** ở WH-MAIN, kho nhánh 0/0, không có chứng từ của lần chạy. Sau tái thử: **68** và **35** ở WH-MAIN; tổng mua **5.000.000 VND**, tổng bán **2.710.000 VND** theo giả định kịch bản.

## 17. Checklist bàn giao bộ lab

1. Có ghi đầy đủ phiên bản Odoo, Frappe/ERPNext, module, image/commit và cấu hình không?
2. Hai stack tách project, cổng, mạng, volume, database/site và tài khoản chưa?
3. Dữ liệu hoàn toàn giả lập và các kết nối ngoài đã được kiểm soát chưa?
4. Hai bộ mapping đều dùng đúng mã quy chiếu hàng, kho, khách hàng, nhà cung cấp, UOM và VND chưa?
5. Tồn đầu kỳ theo từng mặt hàng × kho đã đối soát trước khi backup chưa?
6. Backup baseline thực sự có từ **trước khi** chạy kịch bản chưa?
7. Với Odoo, có đủ **database + filestore** khớp mốc chưa?
8. Với ERPNext, có đủ **database + public/private files** và thông tin cấu hình/khóa cần thiết chưa?
9. Restore đã kiểm tra trên môi trường riêng, không ghi đè nhầm dữ liệu muốn giữ chưa?
10. Sau restore, có kiểm tra số liệu, file, quyền và hoạt động nền chưa?
11. Sau khi chạy lại, có cùng kết quả **68/35** và các tổng tiền tham chiếu chưa?
12. Manifest, checksum, bằng chứng và các giới hạn so sánh đã đủ để người khác tái lập chưa?

## Ghi nhớ

Một lab Odoo–ERPNext đáng tin cậy cần **hai hệ thống cô lập**, **cùng bộ dữ liệu giả lập về mặt nghiệp vụ**, **phiên bản và cấu hình được khóa**, **cùng kịch bản kiểm chứng**, và **khả năng quay về baseline đã đối soát**. Với Odoo, chú ý cả PostgreSQL và filestore; với ERPNext, chú ý database của site, public/private files, cấu hình và phiên bản ứng dụng. **Backup chỉ có giá trị thực tế khi đã restore thử, xác minh được trạng thái và chạy lại kịch bản thành công.** Kết quả bài lab là đầu vào cho đánh giá giải pháp, fit-gap, thiết kế tích hợp, kiểm thử và nghiệm thu ERP; không tự thay thế đánh giá trên môi trường triển khai thật.
