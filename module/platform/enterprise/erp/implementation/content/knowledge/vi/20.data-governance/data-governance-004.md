# Nguồn chuẩn cho khách hàng, nhà cung cấp, vật tư và tài khoản

## 1. Vì sao ERP cần xác định nguồn chuẩn cho dữ liệu chủ?

Một giao dịch ERP chỉ có thể được xử lý chính xác khi các đối tượng liên quan được nhận diện thống nhất. Đơn bán phải gắn với đúng khách hàng và địa chỉ giao hàng; đơn mua phải tham chiếu đúng nhà cung cấp; phiếu nhập/xuất phải dùng đúng mã vật tư, đơn vị tính và quy tắc quản lý lô; bút toán phải dùng đúng tài khoản kế toán và chiều phân tích. Nếu mỗi hệ thống tự tạo mã riêng, cùng một khách hàng có thể xuất hiện nhiều lần, một vật tư có nhiều tên hoặc một nhà cung cấp bị ghi thành nhiều hồ sơ thanh toán.

Trong doanh nghiệp dùng nhiều hệ thống, dữ liệu chủ có thể được tạo hoặc cập nhật ở CRM, ERP, hệ thống quản lý sản phẩm (PIM), WMS, nền tảng mua sắm, cổng nhà cung cấp hoặc hệ thống tài chính. Câu hỏi quan trọng là: **hệ thống nào có thẩm quyền tạo và thay đổi từng thuộc tính, ai chịu trách nhiệm chất lượng, và các hệ thống khác nhận bản cập nhật bằng cách nào?**

**Nguồn chuẩn (source of truth)** là nguồn có thẩm quyền được tổ chức chỉ định cho một miền dữ liệu hoặc một thuộc tính cụ thể. **System of record** là hệ thống được chỉ định lưu và quản lý bản ghi chính thức cho mục đích vận hành hoặc kiểm soát. **Golden record** là bản ghi chuẩn đã được hợp nhất/đối chiếu từ các nguồn, có định danh và thuộc tính được quản trị. Ba khái niệm liên quan nhưng không nhất thiết là cùng một hệ thống.

Trong dịch vụ **ERP_IMPLEMENTATION**, xác định nguồn chuẩn cho khách hàng, nhà cung cấp, vật tư và tài khoản là một phần nền tảng của khảo sát hiện trạng, fit-gap, thiết kế tích hợp, phân quyền, di chuyển dữ liệu, đối soát, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành. Nếu không chốt quyền sở hữu và nguồn chuẩn trước go-live, các hệ thống có thể ghi đè lẫn nhau, tạo trùng dữ liệu và làm sai công nợ, tồn kho hoặc báo cáo tài chính.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt source of truth, system of record, golden record và bản sao tiêu thụ.
- Chỉ định nguồn chuẩn theo domain và theo từng thuộc tính, thay vì mặc định một hệ thống sở hữu mọi dữ liệu.
- Thiết kế mô hình MDM tập trung, liên kết hoặc liên bang phù hợp với cấu trúc doanh nghiệp.
- Xác định data owner, data steward, người tạo, người phê duyệt và người tiêu thụ.
- Quản lý định danh, chuẩn mã, vòng đời, trùng lặp, hợp nhất và thay đổi có hiệu lực.
- Thiết kế đồng bộ, kiểm soát chất lượng, bảo mật, migration và nghiệm thu dữ liệu chủ trong ERP.

## 2. Phân biệt source of truth, system of record và golden record

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| **Source of truth** | Nguồn nào có thẩm quyền đối với giá trị hoặc thuộc tính này? | CRM có thẩm quyền cập nhật thông tin liên hệ bán hàng; ERP/Finance có thẩm quyền trạng thái thanh toán và điều khoản công nợ |
| **System of record (SoR)** | Hệ thống nào lưu bản ghi chính thức và chịu trách nhiệm vòng đời của nó? | ERP lưu mã khách hàng dùng trong đơn hàng, công nợ và hóa đơn |
| **Golden record** | Bản ghi chuẩn nào đại diện cho thực thể sau khi đối chiếu các nguồn? | Hồ sơ khách hàng đã ghép CRM, ERP và cổng thương mại điện tử dưới một Customer ID chuẩn |
| **Consumer/replica** | Hệ thống nào nhận bản sao để thực hiện chức năng riêng? | WMS nhận mã vật tư, đơn vị tính và trạng thái có hiệu lực từ ERP/MDM |
| **Reference data** | Danh mục giá trị dùng chung nào ràng buộc cách phân loại? | Quốc gia, tiền tệ, đơn vị tính, nhóm thuế, điều khoản thanh toán |

Một tổ chức có thể dùng ERP làm system of record cho khách hàng tài chính nhưng CRM là nguồn chuẩn cho tên hiển thị và liên hệ kinh doanh. Cũng có thể dùng MDM làm nơi quản lý golden record rồi phân phối sang ERP và CRM. Điều quan trọng là **quyền sở hữu được định nghĩa ở cấp domain/attribute**, không để nhiều hệ thống cùng có quyền sửa cùng một trường mà không có quy tắc phân xử.

### 2.1. Ví dụ: một khách hàng, nhiều hệ thống

Khách hàng Công ty Minh An xuất hiện trong:

- CRM: tên thương mại, nhân viên phụ trách, cơ hội bán hàng và lịch sử liên hệ.
- ERP: mã khách hàng, pháp nhân bán, điều khoản thanh toán, hạn mức tín dụng, công nợ và hóa đơn.
- E-commerce: tài khoản đăng nhập, giỏ hàng và địa chỉ giao hàng do khách nhập.
- WMS/3PL: địa chỉ nhận hàng, khung giờ giao và hướng dẫn kho.

Không nên để WMS tự sửa mã số thuế hoặc để CRM tự thay đổi tài khoản ngân hàng nhận hoàn tiền. Có thể có nhiều nguồn cho các nhóm thuộc tính khác nhau, nhưng phải có **một chủ sở hữu có thẩm quyền cho từng thuộc tính quan trọng**.

### 2.2. Source of truth có thể khác theo thuộc tính

Ví dụ một bản ghi nhà cung cấp:

| Thuộc tính | Nguồn có thẩm quyền đề xuất | Lý do |
|---|---|---|
| Tên pháp lý, mã số thuế | Hồ sơ pháp lý đã xác minh / quy trình master data do Finance/Procurement quản lý | Cần kiểm tra chứng từ pháp lý và tính duy nhất |
| Địa chỉ đăng ký | Hồ sơ pháp lý/nhà cung cấp đã xác minh | Có thể khác địa chỉ giao hàng |
| Địa chỉ giao hàng | Supplier portal hoặc Procurement sau xác nhận | Phục vụ giao nhận |
| Điều khoản thanh toán | ERP/AP theo hợp đồng đã phê duyệt | Ảnh hưởng công nợ và dòng tiền |
| Tài khoản ngân hàng | Quy trình xác minh độc lập do Treasury/Finance kiểm soát | Rủi ro gian lận thanh toán cao |
| Trạng thái đủ điều kiện mua | Procurement/Compliance theo quy trình phê duyệt | Liên quan điều kiện hợp tác |
| Người liên hệ | CRM/Procurement/Supplier portal tùy mục đích | Thông tin vận hành có thể thay đổi thường xuyên |

Đây là mô hình tham khảo. Chủ sở hữu và bằng chứng phải được doanh nghiệp xác nhận theo pháp nhân, ngành, hợp đồng và chính sách.

## 3. Xác định phạm vi dữ liệu chủ

### 3.1. Bốn domain chính

| Domain | Nội dung chính | Hệ thống có thể tham gia | Rủi ro nếu không có nguồn chuẩn |
|---|---|---|---|
| **Khách hàng (Customer)** | Pháp nhân khách hàng, tên, mã định danh, địa chỉ, nhóm, điều khoản, hạn mức, trạng thái và quan hệ | CRM, ERP/AR, e-commerce, MDM, portal | Trùng khách, sai công nợ, giao sai địa chỉ, vượt hạn mức hoặc lập hóa đơn sai |
| **Nhà cung cấp (Supplier/Vendor)** | Pháp nhân, mã số thuế, địa chỉ, điều khoản, tiền tệ, tài khoản ngân hàng, trạng thái và nhóm mua | ERP/AP, Procurement, Supplier portal, MDM, ngân hàng | Trả nhầm đối tượng, thanh toán sai tài khoản, trùng NCC và sai báo cáo mua |
| **Vật tư/sản phẩm (Material/Item/Product)** | Mã, mô tả, nhóm, đơn vị tính, quy đổi, barcode, thuộc tính tồn kho, lô/serial, định giá và trạng thái | ERP, PIM, PLM, WMS, MES, e-commerce | Trùng mã, sai UOM, tồn kho lệch, mua/bán nhầm hoặc định giá sai |
| **Tài khoản kế toán (GL Account/COA)** | Mã, tên, loại tài khoản, tính chất Nợ/Có, hierarchy, trạng thái, pháp nhân/ledger và quy tắc sử dụng | ERP Finance/GL, consolidation, MDM hoặc hệ thống tài chính tập trung | Định khoản sai, báo cáo không nhất quán, dùng tài khoản hết hiệu lực hoặc sai mapping |

Trong bài này, “tài khoản” là **tài khoản kế toán trong COA/GL**. Tài khoản đăng nhập người dùng, tài khoản ngân hàng và tài khoản thanh toán là các đối tượng riêng, cần quy trình quản trị và kiểm soát riêng. Tài khoản ngân hàng của nhà cung cấp có thể là một thuộc tính rủi ro cao của supplier master nhưng không phải GL account.

### 3.2. Dữ liệu chủ và dữ liệu giao dịch

- **Master data:** khách hàng, nhà cung cấp, vật tư, tài khoản GL, đơn vị tính, điều khoản thanh toán, nhóm thuế.
- **Reference data:** quốc gia, tiền tệ, trạng thái, loại chứng từ, mã ngành, loại đơn vị tính.
- **Transactional data:** đơn mua, đơn bán, hóa đơn, phiếu nhập/xuất, bút toán, khoản thu/chi.
- **Relationship data:** quan hệ khách hàng–địa chỉ, supplier–bank account, vật tư–UOM, vật tư–nhà cung cấp, tài khoản–hierarchy, pháp nhân–ledger.

Không nên coi mọi bảng có mã là master data. Một mã đơn hàng là định danh giao dịch; nó không phải master record. Quan hệ giữa master và transaction phải giữ được lịch sử: chứng từ đã ghi sổ thường phải tham chiếu đúng phiên bản/thuộc tính có hiệu lực tại thời điểm phát sinh.

## 4. Chọn mô hình quản trị nguồn chuẩn

Không có một mô hình MDM phù hợp cho mọi doanh nghiệp. Chọn mô hình dựa trên số pháp nhân, số hệ thống, mức độ tập trung, khả năng quản trị và yêu cầu thời gian thực.

### 4.1. Mô hình tập trung (Centralized)

Một nền tảng hoặc bộ phận trung tâm quản lý tạo/sửa dữ liệu chuẩn; các hệ thống khác tiêu thụ.

~~~text
          Data Owner / MDM Hub
                   |
          Golden Record / Rules
          /        |        \
         v         v         v
       ERP       CRM       WMS/PIM
~~~

**Phù hợp khi:** tập đoàn muốn thống nhất mã và định nghĩa, có đội MDM đủ năng lực, quy trình phê duyệt tập trung và hệ thống có thể tích hợp.

**Ưu điểm:** giảm phân tán, kiểm soát chuẩn dữ liệu và audit dễ hơn; có một điểm quản trị rõ.

**Thách thức:** có thể tạo nút thắt phê duyệt, phụ thuộc vào hub, cần xử lý khi hub gián đoạn và phải thiết kế cơ chế phục vụ hệ thống tiêu thụ.

### 4.2. Mô hình liên kết (Registry/Coexistence)

Các hệ thống nguồn tiếp tục tạo dữ liệu theo vai trò; MDM hoặc registry duy trì định danh chung, mapping và quy tắc hợp nhất. Dữ liệu chi tiết có thể vẫn nằm ở hệ thống nghiệp vụ.

~~~text
     CRM          ERP          PIM/WMS
      \            |             /
       \           |            /
        v          v           v
          Registry / MDM
       (ID liên kết, matching,
        golden record, lineage)
                   |
                   v
           Hệ thống tiêu thụ
~~~

**Phù hợp khi:** tổ chức đã có nhiều hệ thống đang hoạt động và không thể chuyển toàn bộ quyền tạo dữ liệu về một hub ngay lập tức.

**Ưu điểm:** chuyển đổi dần, tận dụng hệ thống hiện có và duy trì quyền chuyên môn của từng domain.

**Thách thức:** cần matching, mapping ID, đồng bộ thay đổi và quy tắc xử lý xung đột rõ ràng.

### 4.3. Mô hình liên bang (Federated)

Các domain owner quản lý dữ liệu của mình theo chuẩn và hợp đồng dữ liệu chung. Một lớp governance cấp tập đoàn định nghĩa tiêu chuẩn, phân quyền, metadata, chất lượng và cách chia sẻ.

**Phù hợp khi:** tập đoàn có nhiều đơn vị tự chủ, khác quốc gia hoặc hệ thống; mỗi domain có chuyên môn và trách nhiệm riêng.

**Ưu điểm:** quyết định gần nơi hiểu dữ liệu, dễ đáp ứng đặc thù địa phương.

**Thách thức:** cần chuẩn dùng chung, quy trình giải quyết xung đột và kiểm tra tuân thủ; nếu governance yếu, dữ liệu dễ phân mảnh.

### 4.4. So sánh lựa chọn

| Tiêu chí | Tập trung | Liên kết | Liên bang |
|---|---|---|---|
| Quyền tạo/sửa | Chủ yếu ở hub/đội trung tâm | Nhiều hệ thống theo domain, registry quản lý ID/quan hệ | Domain owner tại từng đơn vị |
| Chuẩn hóa toàn tập đoàn | Cao nếu hub được quản trị tốt | Cao nếu mapping và quy tắc được thực thi | Phụ thuộc governance và hợp đồng dữ liệu |
| Tốc độ tạo dữ liệu địa phương | Có thể chậm nếu quy trình tập trung | Linh hoạt hơn | Linh hoạt nhất theo domain |
| Tích hợp | Hub là điểm phân phối | Cần đồng bộ nhiều nguồn và registry | Cần hợp đồng/chuẩn liên domain |
| Rủi ro chính | Bottleneck, single point of failure | Xung đột và trùng định danh | Phân mảnh và lệch chuẩn |
| Nhu cầu năng lực MDM | Cao ở trung tâm | Cao về matching/integration | Cao về stewardship và governance |

Nhiều doanh nghiệp dùng mô hình lai: COA và tài khoản GL được quản lý tập trung bởi Finance; sản phẩm có PIM làm nguồn chuẩn cho thuộc tính thương mại; ERP quản lý thuộc tính định giá và tồn kho; CRM quản lý liên hệ khách hàng; MDM duy trì ID chung và quy tắc matching.

## 5. Chỉ định chủ sở hữu và trách nhiệm dữ liệu

Nguồn chuẩn chỉ có ý nghĩa khi có người chịu trách nhiệm. Một hệ thống không thể tự quyết định ai có quyền thay đổi thông tin và ai chấp nhận rủi ro dữ liệu.

### 5.1. Các vai trò

| Vai trò | Trách nhiệm |
|---|---|
| **Data Owner** | Chịu trách nhiệm cuối cùng về định nghĩa, chất lượng, quyền sử dụng và chính sách của domain |
| **Data Steward** | Quản lý quy trình tạo/sửa, kiểm tra dữ liệu, xử lý ngoại lệ và theo dõi KPI |
| **Data Custodian/IT** | Vận hành lưu trữ, bảo mật, backup, tích hợp và kỹ thuật truy cập |
| **Requester/Creator** | Đề nghị tạo hoặc thay đổi dữ liệu, cung cấp hồ sơ và lý do |
| **Approver** | Phê duyệt thay đổi theo thẩm quyền, kiểm soát và phân tách nhiệm vụ |
| **Consumer** | Sử dụng dữ liệu theo hợp đồng và báo lỗi chất lượng |
| **Data Governance Council** | Giải quyết tranh chấp liên domain, thống nhất chuẩn và ưu tiên cải tiến |

Data Owner thường là vai trò nghiệp vụ (Finance, Procurement, Sales, Supply Chain) chứ không mặc định là IT. IT chịu trách nhiệm nền tảng và vận hành kỹ thuật; bộ phận nghiệp vụ chịu trách nhiệm ý nghĩa và tính đúng của dữ liệu.

### 5.2. Ví dụ RACI theo domain

| Hoạt động | Customer | Supplier | Material | GL Account |
|---|---|---|---|---|
| Định nghĩa dữ liệu | Sales/Finance | Procurement/Finance | Product/Supply Chain | Group Controller/Finance |
| Tạo mới | Customer master steward | Supplier master steward | Product/material steward | Finance master steward |
| Xác minh pháp lý/thuế | Finance/Tax | Finance/Tax/Compliance | Theo thuộc tính cần chứng minh | Finance/Accounting |
| Xác nhận điều khoản thương mại | Sales/Finance | Procurement/Finance | Product/Procurement | Không áp dụng |
| Xác nhận kế toán | AR/Finance | AP/Finance | Inventory/Costing | Group Controller |
| Phê duyệt thay đổi nhạy cảm | Process owner/Finance | Finance/Treasury/Compliance | Supply Chain/Quality | Controller/Chief Accountant theo ủy quyền |
| Vận hành tích hợp | IT/Data team | IT/Data team | IT/Data team | Finance Systems/IT |

Ma trận thực tế cần nêu rõ người/nhóm, người thay thế, hạn xử lý và cấp escalation. Với thay đổi tài khoản ngân hàng nhà cung cấp, cần xác minh độc lập qua kênh đáng tin cậy; không phê duyệt chỉ dựa trên email hoặc tài liệu vừa nhận.

## 6. Thiết kế định danh và chuẩn mã

### 6.1. Phân biệt mã nội bộ và mã bên ngoài

Một thực thể có thể có nhiều định danh:

- **Enterprise ID/Global ID:** định danh chuẩn trong toàn tập đoàn hoặc MDM.
- **ERP Customer/Vendor/Material ID:** mã trong từng instance hoặc pháp nhân.
- **External ID:** mã khách/NCC/vật tư do đối tác, cơ quan hoặc hệ thống ngoài cấp.
- **Natural identifier:** thuộc tính tự nhiên như mã số thuế, GTIN/barcode hoặc số đăng ký pháp nhân.

Không nên dùng một thuộc tính tự nhiên làm khóa chính duy nhất nếu nó có thể thay đổi, bị cấp lại, trùng giữa phạm vi hoặc không có ở mọi thực thể. Mã số thuế có thể là thuộc tính định danh quan trọng nhưng không thay thế Global ID trong mọi trường hợp.

### 6.2. Nguyên tắc mã hóa

- Mã duy nhất trong phạm vi đã công bố (toàn tập đoàn, pháp nhân, loại đối tượng hoặc hệ thống).
- Không mã hóa quá nhiều ý nghĩa biến động vào ID. Ví dụ mã khách hàng không nên phụ thuộc vào khu vực nếu khách có thể chuyển vùng.
- Giữ mã nguồn và mapping khi hợp nhất dữ liệu từ hệ thống cũ.
- Không tái sử dụng mã đã ngừng nếu lịch sử giao dịch cần truy vết.
- Quy định chữ hoa/thường, dấu, khoảng trắng, độ dài, ký tự đặc biệt và quy tắc số 0 đầu.
- Có quy trình cấp mã, chống trùng, giữ chỗ, ngừng dùng và xử lý mã ngoài.

### 6.3. Natural key và surrogate key

**Natural key** có ý nghĩa ngoài đời, ví dụ mã số thuế hoặc GTIN. **Surrogate key** là ID kỹ thuật do hệ thống cấp, không mang ý nghĩa nghiệp vụ. Có thể dùng surrogate key làm khóa nội bộ ổn định và lưu natural key như thuộc tính có kiểm soát.

Nếu một khách hàng thay đổi tên pháp lý, không nhất thiết phải cấp ID mới. Nếu hai hồ sơ được xác định là cùng một pháp nhân, có thể hợp nhất dưới một Global ID và giữ alias/legacy ID để tra cứu. Nếu hai chi nhánh là hai pháp nhân riêng, không được hợp nhất chỉ vì cùng thương hiệu hoặc cùng địa chỉ liên hệ.

## 7. Nguồn chuẩn cho khách hàng

### 7.1. Các thuộc tính khách hàng thường gặp

| Nhóm thuộc tính | Ví dụ | Nguồn/owner tham khảo |
|---|---|---|
| Định danh | Global ID, ERP customer ID, mã số thuế, số đăng ký | Customer master/Finance |
| Pháp lý | Tên pháp lý, loại hình, quốc gia, địa chỉ đăng ký | Hồ sơ pháp lý được xác minh |
| Thương mại | Nhóm khách, phân khúc, sales territory, account manager | CRM/Sales |
| Tài chính | Điều khoản thanh toán, hạn mức, trạng thái tín dụng, currency | ERP/AR/Credit control |
| Giao nhận | Ship-to, bill-to, địa chỉ, khung giờ, hướng dẫn | ERP/Customer portal/WMS theo quy trình |
| Thuế | Tax category, tax ID, điều kiện áp dụng | Finance/Tax |
| Liên hệ | Người liên hệ, email, điện thoại, chức năng | CRM/Customer portal |
| Trạng thái | Prospect, active, blocked, inactive, archived | Workflow theo vai trò |

### 7.2. Quy trình tạo mới khách hàng

1. Người đề nghị gửi thông tin và mục đích tạo (bán hàng, thanh toán, bảo hành, giao hàng).
2. Hệ thống tìm kiếm hồ sơ hiện có bằng mã số thuế, tên chuẩn hóa, địa chỉ và định danh ngoài.
3. Data steward kiểm tra khả năng trùng; nếu có nhiều ứng viên thì yêu cầu xác minh.
4. Finance/Tax xác minh thuộc tính pháp lý và thuế theo quy định áp dụng.
5. Sales/Finance xác định nhóm, điều khoản, hạn mức và phạm vi pháp nhân.
6. Người có thẩm quyền phê duyệt các trường nhạy cảm.
7. Cấp Global ID/ERP ID, ghi mapping và phát sự kiện đồng bộ đến hệ thống tiêu thụ.
8. Theo dõi lỗi đồng bộ và xác nhận các hệ thống nhận đúng mã/thuộc tính.

### 7.3. Khách hàng có nhiều vai trò hoặc pháp nhân

Một tập đoàn khách hàng có thể gồm nhiều pháp nhân mua hàng, nhiều địa điểm giao nhận và nhiều người thanh toán. Thiết kế cần phân biệt:

- **Customer group/parent:** quan hệ tập đoàn hoặc công ty mẹ.
- **Legal customer:** pháp nhân thực tế ký hợp đồng và chịu nghĩa vụ thanh toán.
- **Bill-to:** đối tượng nhận hóa đơn.
- **Ship-to:** địa điểm nhận hàng.
- **Payer:** đối tượng thanh toán nếu khác bill-to.
- **Contact:** cá nhân liên hệ, không đồng nhất với pháp nhân.

Không gộp mọi địa điểm hoặc pháp nhân thành một customer record duy nhất nếu điều đó làm sai thuế, công nợ, hợp đồng hoặc báo cáo pháp nhân. Có thể duy trì hierarchy để xem tổng quan tập đoàn mà vẫn giữ bản ghi giao dịch đúng.

### 7.4. Một pháp nhân có thể vừa là khách hàng vừa là nhà cung cấp

Một đối tác có thể mua hàng của doanh nghiệp ở một giao dịch và cung cấp dịch vụ/hàng hóa ở giao dịch khác. Nếu hệ thống hỗ trợ mô hình Party/Business Partner chung, nên giữ **một định danh thực thể pháp lý** và gắn các vai trò Customer và Supplier riêng, mỗi vai trò có thuộc tính, trạng thái, quy trình phê duyệt và quyền sử dụng tương ứng. Không sao chép cùng một pháp nhân thành hai thực thể không liên kết nếu điều đó làm mất khả năng đối chiếu và kiểm soát.

Tuy nhiên, không được gộp hồ sơ chỉ vì tên thương mại hoặc địa chỉ giống nhau. Phải xác minh cùng pháp nhân, giữ riêng thông tin AR và AP, điều khoản bán và mua, trạng thái tín dụng và trạng thái đủ điều kiện cung ứng. Việc bù trừ công nợ hai chiều (nếu có) là quyết định kế toán/pháp lý riêng, không tự phát sinh chỉ vì hai vai trò dùng chung một Party ID.

## 8. Nguồn chuẩn cho nhà cung cấp

### 8.1. Các thuộc tính nhà cung cấp

| Nhóm thuộc tính | Ví dụ | Nguồn/owner tham khảo |
|---|---|---|
| Định danh pháp lý | Tên, mã số thuế, quốc gia, số đăng ký | Supplier master/Compliance/Finance |
| Phân loại mua | Nhóm hàng/dịch vụ, category, buyer owner | Procurement |
| Điều khoản | Payment terms, currency, incoterms, phương thức giao | Procurement/Finance |
| Thuế | Tax category, withholding, chứng từ thuế | Tax/Finance |
| Thanh toán | Bank account, beneficiary, payment method | Treasury/Finance qua xác minh độc lập |
| Chất lượng | Chứng nhận, đánh giá, trạng thái đủ điều kiện | Quality/Procurement |
| Giao nhận | Địa chỉ, lead time, lịch nhận, contact | Procurement/Warehouse |
| Trạng thái | Đề xuất, đang thẩm định, được duyệt, blocked, inactive | Supplier governance workflow |

### 8.2. Tạo mới và thay đổi nhà cung cấp

Supplier master có rủi ro gian lận thanh toán cao. Quy trình nên bao gồm:

1. Tìm trùng theo mã số thuế, tên pháp lý, địa chỉ, số đăng ký và tài khoản ngân hàng đã được bảo vệ.
2. Thu thập hồ sơ và xác minh tính hợp lệ theo chính sách.
3. Xác định pháp nhân, nhóm mua, tiền tệ, điều khoản và phạm vi cung ứng.
4. Tạo hồ sơ ở trạng thái pending hoặc blocked cho đến khi đủ phê duyệt.
5. Xác minh tài khoản ngân hàng qua kênh độc lập đã đăng ký, không chỉ phản hồi email trong cùng chuỗi yêu cầu thay đổi.
6. Phê duyệt tách biệt giữa người yêu cầu, người tạo và người duyệt khi chính sách yêu cầu.
7. Phát thông báo thay đổi có kiểm soát đến AP, Procurement, payment platform và hệ thống liên quan.

### 8.3. Không nhầm thay đổi hồ sơ với thay đổi quyền thanh toán

Đổi địa chỉ giao hàng có thể là thay đổi vận hành thông thường; đổi tài khoản ngân hàng nhận tiền có thể dẫn đến chuyển tiền sai đối tượng. Có thể dùng cùng một supplier master nhưng phải có **mức kiểm soát theo thuộc tính**:

- Thay đổi contact: kiểm tra quyền và audit.
- Thay đổi điều khoản thanh toán: phê duyệt theo DOA/Finance.
- Thay đổi mã số thuế/tên pháp lý: xác minh hồ sơ và ảnh hưởng hóa đơn.
- Thay đổi tài khoản ngân hàng: xác minh độc lập, phê duyệt kép hoặc kiểm soát tương đương, có thể áp dụng thời gian chờ theo chính sách.

Không để người dùng có quyền sửa địa chỉ hoặc contact đồng thời tự duyệt thay đổi bank account và phát hành payment.

## 9. Nguồn chuẩn cho vật tư/sản phẩm

### 9.1. Phân biệt material, product và SKU

Tùy mô hình ERP, các khái niệm có thể được tổ chức khác nhau:

- **Material/item:** đối tượng được mua, tồn kho, sản xuất, tiêu hao hoặc bán.
- **Product:** khái niệm sản phẩm thương mại, có mô tả, thương hiệu, thuộc tính và nội dung hiển thị.
- **SKU/variant:** phiên bản cụ thể có thể phân biệt theo kích thước, màu, quy cách hoặc cấu hình.
- **Service item:** dịch vụ được mua/bán nhưng không quản lý tồn kho vật lý như hàng hóa.

Một sản phẩm thương mại có thể có nhiều SKU; một vật tư nội bộ có thể không phải sản phẩm bán cho khách. Không ép tất cả vào một loại item nếu điều đó làm sai quy tắc mua, tồn, định giá, sản xuất hoặc bán hàng.

### 9.2. Các thuộc tính quan trọng

| Nhóm thuộc tính | Ví dụ | Nguồn/owner tham khảo |
|---|---|---|
| Định danh | Material ID, SKU, GTIN, mã legacy | ERP/MDM/Product owner |
| Mô tả | Tên ngắn, mô tả dài, ngôn ngữ, brand | PIM/Product |
| Phân loại | Item group, product hierarchy, commodity code | Product/Supply Chain |
| Đơn vị tính | Base UOM, purchase UOM, sales UOM, conversion | Supply Chain/ERP |
| Mua hàng | Preferred supplier, lead time, minimum order | Procurement |
| Kho | Warehouse, storage condition, lot/serial, shelf life | Warehouse/Quality |
| Định giá | Costing method, valuation class, inventory account group | Finance/Costing |
| Bán hàng | Sales unit, price group, tax category, channel restrictions | Sales/Tax |
| Chất lượng/an toàn | Spec, certificate, hazardous/storage attributes | Quality/Compliance |
| Vòng đời | Draft, approved, active, blocked, obsolete | Product/Data governance |

### 9.3. Đơn vị tính và quy đổi

UOM là thuộc tính rủi ro cao vì sai quy đổi có thể làm sai tồn kho, giá vốn, đặt hàng và giao hàng. Ví dụ:

- 1 thùng = 12 hộp.
- 1 hộp = 10 chiếc.
- 1 thùng = 120 chiếc.

Phải xác định UOM cơ sở, hướng quy đổi, độ chính xác, quy tắc làm tròn và UOM nào được phép trong mua/bán/tồn. Không chỉ lưu chuỗi “BOX” hoặc “CASE” mà không có định nghĩa chuẩn và hệ số quy đổi có hiệu lực.

### 9.4. Vật tư quản lý lô/serial và hạn dùng

Quyết định quản lý lot/serial, shelf life, batch attributes và chất lượng ảnh hưởng trực tiếp đến quy trình kho. Nếu đổi một vật tư từ không quản lý lô sang có quản lý lô sau khi đã phát sinh tồn, cần kế hoạch chuyển đổi số dư theo lô, kiểm kê và kiểm thử; không chỉ bật một cờ trong master.

## 10. Nguồn chuẩn cho tài khoản kế toán

### 10.1. Phạm vi account master

Tài khoản GL/COA thường gồm:

- Mã tài khoản và tên theo ngôn ngữ.
- Nhóm/loại tài khoản (tài sản, nợ, vốn, doanh thu, chi phí…).
- Tính chất số dư và quy tắc ghi Nợ/Có.
- Hierarchy và reporting line.
- Pháp nhân, chart of accounts hoặc ledger áp dụng.
- Trạng thái, ngày hiệu lực và ngày ngừng sử dụng.
- Yêu cầu dimension, reconciliation hoặc control account.
- Mapping local COA ↔ group COA.
- Quy tắc posting/account determination liên quan.

### 10.2. Ai là nguồn chuẩn?

Thông thường Finance/Group Controller sở hữu định nghĩa COA và chính sách tài khoản; ERP Finance là system of record cho cấu hình được dùng khi ghi sổ; hệ thống hợp nhất có thể duy trì group COA hoặc mapping cấp tập đoàn. IT quản lý cấu hình kỹ thuật và triển khai theo phê duyệt, không tự quyết định bản chất kế toán.

### 10.3. Quy trình tạo và thay đổi GL account

1. Kế toán/Finance đề nghị tài khoản mới, nêu bản chất, mục tiêu báo cáo và giao dịch sử dụng.
2. Kiểm tra tài khoản tương tự, tránh tạo trùng hoặc tạo tài khoản chỉ để thay cho dimension.
3. Xác định chart, pháp nhân, loại tài khoản, hierarchy, control/reconciliation và dimension bắt buộc.
4. Xác định mapping group COA, reporting line và account determination rule liên quan.
5. Finance Controller/Chief Accountant hoặc người được ủy quyền phê duyệt.
6. IT cấu hình theo change request, kiểm thử posting và báo cáo.
7. Đưa vào sử dụng từ ngày hiệu lực; theo dõi giao dịch đầu tiên và khóa/ẩn theo chính sách khi ngừng.

Không sửa hoặc xóa tài khoản đã có giao dịch lịch sử chỉ để làm gọn danh mục. Tài khoản không còn dùng nên được khóa cho giao dịch mới, giữ lịch sử và xác định cách trình bày/mapping cho kỳ sau.

## 11. Vòng đời dữ liệu chủ

Mọi domain cần quy trình vòng đời từ đề nghị đến ngừng sử dụng. Trạng thái có thể khác nhau theo ERP, nhưng ý nghĩa và điều kiện chuyển trạng thái phải được thống nhất.

~~~text
Request / Draft
      |
      v
Validation & Duplicate Check
      |
      v
Review / Enrichment
      |
      v
Approval
      |
      v
Active / Published
      |
      +------> Change Request ------> Review/Approval
      |
      v
Blocked / Suspended (nếu cần)
      |
      v
Inactive / Obsolete
      |
      v
Archived (theo retention và chính sách)
~~~

### 11.1. Tạo mới

Kiểm tra định danh, hồ sơ, thuộc tính bắt buộc, trùng lặp, quan hệ và người phê duyệt. Không phát hành bản ghi active khi dữ liệu pháp lý hoặc tài chính bắt buộc còn thiếu.

### 11.2. Thay đổi

Mỗi thay đổi cần biết trường nào được sửa, lý do, người yêu cầu, người duyệt, ngày hiệu lực và hệ thống tiêu thụ bị ảnh hưởng. Thay đổi địa chỉ không nhất thiết làm thay đổi lịch sử hóa đơn; thay đổi điều khoản thanh toán có thể chỉ áp dụng cho đơn mới hoặc chứng từ sau ngày hiệu lực theo chính sách.

### 11.3. Chặn và ngừng sử dụng

Blocked có thể ngăn giao dịch mới do rủi ro tín dụng, compliance, gian lận hoặc lỗi dữ liệu; inactive/obsolete có thể dùng khi thực thể không còn hoạt động. Cần xác định giao dịch mở, hợp đồng, công nợ, tồn và chứng từ lịch sử xử lý thế nào trước khi khóa.

### 11.4. Lưu trữ và xóa

Không xóa bản ghi chỉ vì không còn sử dụng nếu cần giữ lịch sử giao dịch, audit hoặc nghĩa vụ lưu trữ. Việc xóa/ẩn danh dữ liệu cá nhân phải tuân theo cơ sở pháp lý, retention và yêu cầu hợp đồng. Có thể tách trạng thái nghiệp vụ khỏi quy trình xóa dữ liệu kỹ thuật.

## 12. Quản lý trùng lặp, matching, merge và unmerge

### 12.1. Phát hiện trùng

Tín hiệu có thể dùng:

- Exact match theo mã số thuế, GTIN, mã đăng ký hoặc ID bên ngoài.
- So khớp tên chuẩn hóa, địa chỉ, điện thoại, email hoặc tài khoản ngân hàng đã được bảo vệ.
- Fuzzy matching theo dấu, viết tắt, lỗi gõ, thứ tự từ và tên thương mại.
- Quan hệ cha/con, pháp nhân, địa chỉ và nhóm đối tượng.
- Kiểm tra theo domain và phạm vi pháp lý; cùng tên không có nghĩa cùng thực thể.

Fuzzy match chỉ tạo **ứng viên cần xem xét**, không tự động hợp nhất các bản ghi quan trọng chỉ dựa trên điểm tương đồng. Với khách hàng hoặc nhà cung cấp khác pháp nhân, hợp nhất nhầm có thể làm sai hợp đồng, thuế, công nợ và thanh toán.

### 12.2. Quy trình merge

1. Tạo danh sách candidate duplicates cùng bằng chứng và mức độ tương đồng.
2. Data steward kiểm tra hồ sơ, giao dịch, pháp nhân và quan hệ.
3. Xác định bản ghi sống sót (survivor/golden record) theo quy tắc được duyệt.
4. Ghi alias/legacy ID và cross-reference để hệ thống nguồn cũ vẫn truy được.
5. Chuyển quan hệ và tham chiếu theo kế hoạch, tránh thay đổi chứng từ đã ghi sổ.
6. Thông báo đến các hệ thống tiêu thụ và xác nhận đồng bộ.
7. Lưu người duyệt, thời điểm, bằng chứng và khả năng khôi phục thao tác.

### 12.3. Khi nào không nên merge?

- Hai hồ sơ là hai pháp nhân riêng dù cùng thương hiệu/tập đoàn.
- Một hồ sơ là ship-to/site, hồ sơ còn lại là bill-to/payer và mô hình cần giữ vai trò khác nhau.
- Hai mã vật tư có quy cách, đơn vị tính, lot/serial hoặc thuộc tính định giá khác.
- Hai tài khoản GL có bản chất hoặc reporting treatment khác nhau.
- Chưa xác minh được thông tin định danh hoặc đang có giao dịch mở ảnh hưởng.

### 12.4. Unmerge và sửa lỗi hợp nhất

Nếu phát hiện merge sai, cần quy trình unmerge có thẩm quyền:

- Xác định quan hệ và giao dịch bị ảnh hưởng.
- Khôi phục ID và mapping trước/sau.
- Phân bổ lại quan hệ chỉ khi có bằng chứng; không tự di chuyển chứng từ đã ghi sổ.
- Đồng bộ sửa sai tới các hệ thống tiêu thụ.
- Kiểm tra duplicate mới phát sinh và đối soát báo cáo.
- Lưu audit trail và đánh giá nguyên nhân gốc.

## 13. Đồng bộ dữ liệu chủ giữa ERP và hệ thống khác

### 13.1. Mô hình publish/subscribe

Một nguồn chuẩn phát sự kiện khi dữ liệu được tạo hoặc thay đổi; các hệ thống tiêu thụ nhận và cập nhật bản sao của mình.

~~~mermaid
flowchart LR
  A["Data Owner / Steward"] --> B["MDM hoặc SoR"]
  B --> C["Validation, approval, version"]
  C --> D["Publish event / API"]
  D --> E["Integration layer"]
  E --> F["ERP"]
  E --> G["CRM"]
  E --> H["WMS / PIM / Portal"]
  F --> I["Acknowledgement / DQ monitoring"]
  G --> I
  H --> I
  I --> J["Exception queue / reconciliation"]
~~~

Đây là luồng logic. Có thể dùng API đồng bộ, event streaming, message broker, batch file hoặc CDC. Lựa chọn phụ thuộc latency, khối lượng, khả năng hệ thống và yêu cầu kiểm soát.

### 13.2. Các trường thông tin cần truyền

- Global ID và mã local/ERP.
- Domain và loại sự kiện (create, update, block, deactivate, merge).
- Version hoặc sequence number.
- Effective from/to và timestamp phát hành.
- Thuộc tính thay đổi hoặc snapshot đầy đủ tùy hợp đồng dữ liệu.
- Nguồn, người/ứng dụng thực hiện và correlation ID.
- Trạng thái phê duyệt và phân loại nhạy cảm.

### 13.3. Idempotency, thứ tự và xử lý lỗi

Một message có thể được gửi lại do timeout hoặc retry. Hệ thống nhận phải nhận diện cùng event ID/version để không tạo hai khách hàng, hai nhà cung cấp hoặc hai vật tư. Nếu nhận version cũ sau version mới, cần kiểm tra sequence/effective date để không ghi đè dữ liệu mới bằng dữ liệu cũ.

Các tình huống cần thiết kế:

- Message trùng hoặc gửi lại.
- Message đến sai thứ tự.
- Consumer ngừng hoạt động hoặc queue bị đầy.
- Thuộc tính không hợp lệ ở hệ thống nhận.
- Một hệ thống nhận thành công, hệ thống khác lỗi.
- Merge/block/deactivate cần lan tới nhiều hệ thống.
- Thay đổi cần được áp dụng theo ngày hiệu lực thay vì ngay lập tức.

Không coi HTTP 200 hoặc file đã gửi là bằng chứng tất cả hệ thống đã cập nhật. Cần acknowledgement, exception queue, retry an toàn và báo cáo đối soát theo Global ID/version.

### 13.4. Không đồng bộ hai chiều không kiểm soát

Nếu ERP và CRM đều có thể sửa tên khách hàng và cả hai phát update qua lại, dữ liệu có thể tạo vòng lặp ghi đè. Cần chỉ định:

- Thuộc tính nào do hệ thống nào sở hữu.
- Hệ thống nào được phép đề xuất thay đổi.
- Ai phê duyệt thay đổi nhạy cảm.
- Cách xử lý xung đột và nguồn ưu tiên.
- Khi nào hệ thống tiêu thụ chỉ được đọc.

Có thể cho phép cập nhật hai chiều ở một số thuộc tính nếu có quy tắc rõ ràng, nhưng phải tránh **last write wins** cho dữ liệu pháp lý, tài chính hoặc nhạy cảm nếu không có kiểm soát.

## 14. Bảng source of truth tham khảo theo domain

Ma trận sau là điểm khởi đầu cho workshop thiết kế. Doanh nghiệp cần xác nhận theo kiến trúc và trách nhiệm thực tế.

| Domain/attribute | Nguồn chuẩn gợi ý | Hệ thống tiêu thụ | Kiểm soát chính |
|---|---|---|---|
| Customer legal identity | MDM hoặc ERP customer governance sau xác minh Finance/Tax | ERP, CRM, e-commerce, billing | Duplicate check, bằng chứng pháp lý, ngày hiệu lực |
| Customer sales contact | CRM | ERP, portal theo nhu cầu | Consent/retention, quyền sửa, audit |
| Customer credit limit/terms | ERP Finance/Credit | Sales order, AR, CRM chỉ đọc hoặc hiển thị | Phê duyệt hạn mức, SoD, lịch sử thay đổi |
| Customer ship-to | ERP/MDM hoặc portal đã xác minh theo quy trình | WMS, TMS, e-commerce | Quan hệ bill-to/ship-to, validation địa chỉ |
| Supplier legal identity | MDM/ERP supplier governance sau xác minh | AP, Procurement, portal | Tax/legal validation, duplicate check |
| Supplier bank account | Treasury/Finance controlled workflow | Payment platform/ERP AP | Xác minh độc lập, phê duyệt tách biệt, audit |
| Supplier terms/status | Procurement + Finance theo thuộc tính | ERP Purchasing/AP | Hợp đồng, DOA, blocked status |
| Material identity/base UOM | ERP/MDM hoặc PIM với phê duyệt Supply Chain | WMS, MES, Procurement, Sales | Unique ID, UOM conversion, duplicate check |
| Product description/marketing attributes | PIM/Product | E-commerce, CRM, ERP theo nhu cầu | Version, localization, approval |
| Inventory/valuation attributes | ERP Finance/Inventory | WMS, costing, GL | Valuation class, lot/serial, account determination |
| GL account/COA | Finance/Group Controller qua ERP Finance/MDM | Subledger, consolidation, reporting | Approval, effective date, hierarchy, posting tests |
| UOM/currency/country/tax code reference | Domain owner được chỉ định, có thể qua MDM | ERP và hệ thống tích hợp | Chuẩn mã, ngày hiệu lực, cập nhật theo chính sách |

Một số thuộc tính có thể cần **nguồn pháp lý bên ngoài để xác minh** nhưng hệ thống nội bộ vẫn là SoR lưu trạng thái đã xác minh. Không nhầm nguồn bằng chứng bên ngoài với hệ thống quản lý vòng đời bản ghi trong doanh nghiệp.

## 15. Chất lượng dữ liệu và KPI

Nguồn chuẩn không đảm bảo dữ liệu luôn đúng. Cần đo chất lượng theo các chiều có thể kiểm chứng:

| Chiều chất lượng | Ý nghĩa | Ví dụ KPI |
|---|---|---|
| **Completeness** | Trường bắt buộc có dữ liệu | % customer/vendor/material thiếu trường bắt buộc |
| **Uniqueness** | Không có bản ghi trùng theo quy tắc | Số candidate duplicate chưa xử lý / tổng active records |
| **Validity** | Giá trị đúng định dạng và danh mục | % tax ID, UOM, currency, account code hợp lệ |
| **Consistency** | Các hệ thống dùng cùng giá trị có thẩm quyền | % Global ID có version khác nhau giữa ERP/CRM/WMS |
| **Accuracy** | Giá trị đúng với bằng chứng/nguồn được xác minh | % mẫu kiểm tra khớp hồ sơ pháp lý hoặc chứng từ |
| **Timeliness** | Thay đổi đến consumer trong SLA | P95 thời gian publish-to-consume |
| **Integrity** | Quan hệ giữa bản ghi hợp lệ | % material có UOM conversion, supplier có payment term hợp lệ |
| **Traceability** | Thay đổi có nguồn và người chịu trách nhiệm | % thay đổi có request, approver, timestamp và version |

### 15.1. Ví dụ KPI cho từng domain

- **Customer:** tỷ lệ khách active thiếu tax ID khi bắt buộc; duplicate theo tax ID; tỷ lệ địa chỉ giao hàng bị trả lại; thời gian phê duyệt hồ sơ mới.
- **Supplier:** tỷ lệ supplier active thiếu hồ sơ bắt buộc; thay đổi bank account chưa xác minh; duplicate theo tax ID; số payment bị giữ do master mismatch.
- **Material:** mã vật tư trùng; UOM conversion thiếu; vật tư active không có valuation/account determination; SKU không có barcode khi quy trình yêu cầu.
- **GL account:** tài khoản không có owner; tài khoản active nhưng chưa mapping group/reporting line; tài khoản mới chưa test posting; tài khoản không dùng nhưng vẫn cho phép ghi sổ.

### 15.2. Ngưỡng và xử lý ngoại lệ

KPI cần có owner, mẫu số, nguồn đo, tần suất, ngưỡng và hành động. Ví dụ, “tỷ lệ duplicate dưới 1%” không đủ nếu 1% đó gồm supplier có cùng tài khoản ngân hàng hoặc khách hàng sai pháp nhân. Cần phân tầng theo rủi ro, không chỉ dùng một ngưỡng tổng.

## 16. Bảo mật và quyền truy cập dữ liệu chủ

Master data có thể chứa dữ liệu cá nhân, thông tin thuế, tài khoản ngân hàng, điều khoản thương mại, giá mua và dữ liệu tài chính. Quyền truy cập cần theo **mục đích và thuộc tính**, không chỉ theo quyền vào module.

### 16.1. Nguyên tắc kiểm soát

- Least privilege: chỉ cấp quyền cần thiết để thực hiện vai trò.
- SoD: tách người đề nghị, người tạo, người phê duyệt và người thực hiện thanh toán/ghi sổ khi phù hợp.
- Field-level access: giới hạn xem/sửa trường nhạy cảm như bank account, credit limit và tax ID.
- Masking: che một phần thông tin khi không cần hiển thị đầy đủ.
- MFA và xác thực tăng cường cho thao tác nhạy cảm.
- Audit log bất biến hoặc được bảo vệ theo chính sách, có cảnh báo thay đổi bất thường.
- Rà soát quyền định kỳ và thu hồi khi chuyển vai trò/nghỉ việc.
- Bảo vệ dữ liệu trong môi trường test, migration và hỗ trợ nhà cung cấp.

### 16.2. Ví dụ SoD với thay đổi tài khoản ngân hàng NCC

| Bước | Vai trò | Kiểm soát |
|---|---|---|
| Đề nghị thay đổi | Supplier/Procurement contact | Có hồ sơ và lý do |
| Xác minh | Treasury/AP độc lập | Xác nhận qua kênh đã đăng ký |
| Cập nhật | Supplier master steward | Không tự phê duyệt yêu cầu của mình |
| Phê duyệt | Finance approver theo DOA | Xác nhận bằng chứng và rủi ro |
| Sử dụng thanh toán | Payment process/authorized approver | Kiểm tra trạng thái master và payment controls |
| Rà soát | Internal control/audit | Kiểm tra log, quyền và thay đổi bất thường |

## 17. Migration dữ liệu chủ khi triển khai ERP

### 17.1. Không chỉ copy dữ liệu nguồn

Trước khi nạp vào ERP mới, cần xác định:

- Domain và thuộc tính nào được chuyển, thuộc tính nào được giữ ở hệ thống nguồn.
- Global ID, ERP ID, legacy ID và external ID.
- Bản ghi trùng, không hoạt động, bị block hoặc thiếu hồ sơ.
- Quan hệ customer parent/child, bill-to/ship-to/payer.
- Supplier bank account, payment terms và trạng thái phê duyệt.
- Material/UOM, barcode, lot/serial, valuation class và trạng thái.
- COA, hierarchy, group mapping, dimension và effective date.
- Lịch sử cần tra cứu và giao dịch mở tham chiếu đến master.

### 17.2. Các vòng migration

1. **Profiling:** đo completeness, uniqueness, validity, consistency và relationship integrity.
2. **Cleansing:** chuẩn hóa tên, địa chỉ, mã, UOM và giá trị reference; xử lý duplicate theo phê duyệt.
3. **Mapping:** source ID → Global ID → target ERP ID; lưu alias và legacy cross-reference.
4. **Enrichment:** bổ sung trường bắt buộc từ nguồn được xác minh, không tự suy đoán.
5. **Load rehearsal:** nạp thử, kiểm tra lỗi, quan hệ, quyền và tích hợp.
6. **Reconciliation:** so số lượng bản ghi, số dư liên quan, trạng thái, quan hệ và ngoại lệ.
7. **Cutover delta:** khóa thay đổi theo lịch, trích delta, nạp và đối chiếu version cuối.
8. **Business sign-off:** data owner xác nhận bản ghi và consumer xác nhận sử dụng được.

### 17.3. Ví dụ migration khách hàng

Hệ thống cũ có:

- CRM: C-100 – Công ty Minh An, tax ID 0312345678.
- ERP cũ: 00045 – MINH AN CO., tax ID 0312345678.
- E-commerce: EC-778 – Minh An Online.

Sau khi xác minh đây là cùng một pháp nhân giao dịch, MDM có thể cấp **Global Customer ID GC-00081**, giữ ba mã nguồn như alias và mapping sang ERP mới CU-0081. Không xóa mã cũ khỏi cross-reference vì đơn hàng và hóa đơn lịch sử vẫn tham chiếu đến chúng.

Nếu C-101 là một công ty con có mã số thuế khác, dù cùng tập đoàn Minh An, phải giữ một legal customer riêng và liên kết parent/customer group; không merge thành cùng pháp nhân.

### 17.4. Ví dụ migration vật tư và tài khoản

- Hai mã vật tư có tên gần giống nhưng khác UOM hoặc quy cách đóng gói không được tự động gộp.
- Một mã vật tư có UOM CASE nhưng không rõ hệ số quy đổi không được nạp active cho giao dịch kho nếu quy trình cần quy đổi.
- Một GL account có số dư hoặc phát sinh lịch sử không được xóa; cần map sang target COA, giữ ngày hiệu lực và xác nhận báo cáo.
- Tài khoản mới cần được test định khoản trước khi cho phép posting trong production.

## 18. Kiểm thử và tiêu chí nghiệm thu nguồn chuẩn

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **MDM-01** | Tạo customer có tax ID đã tồn tại | Cảnh báo duplicate/candidate, không tạo bản ghi active trùng |
| **MDM-02** | Hai pháp nhân cùng tập đoàn nhưng tax ID khác | Giữ legal customer riêng, liên kết parent nếu phù hợp |
| **MDM-03** | Thay đổi customer credit limit | Có đúng approver, effective date và audit |
| **MDM-04** | Thay đổi supplier bank account | Bắt buộc xác minh độc lập và phê duyệt theo chính sách |
| **MDM-05** | Supplier bị block | Không thể tạo giao dịch mua/thanh toán mới trái chính sách |
| **MDM-06** | Tạo material trùng GTIN hoặc mã nguồn | Cảnh báo và xử lý matching |
| **MDM-07** | Material thiếu UOM conversion bắt buộc | Không active cho giao dịch cần quy đổi |
| **MDM-08** | Material đổi lot/serial policy khi đã có tồn | Yêu cầu kế hoạch chuyển đổi và kiểm kê |
| **MDM-09** | Tạo GL account mới | Có owner, hierarchy, mapping, effective date và phê duyệt |
| **MDM-10** | Khóa GL account đã có lịch sử | Chặn posting mới nhưng giữ được báo cáo/chứng từ lịch sử |
| **MDM-11** | Message master data gửi lại cùng event ID | Consumer xử lý idempotent, không tạo trùng |
| **MDM-12** | Message version cũ đến sau version mới | Không ghi đè bản ghi mới bằng version cũ |
| **MDM-13** | Một consumer đồng bộ lỗi | Có acknowledgement/error queue, retry và reconciliation |
| **MDM-14** | Merge hai customer record | Giữ alias, lineage, quan hệ và audit; không làm sai chứng từ cũ |
| **MDM-15** | Người dùng không đủ quyền sửa trường nhạy cảm | Bị chặn hoặc chuyển approval; log đầy đủ |
| **MDM-16** | Cutover delta có bản ghi thay đổi sát thời điểm khóa | Bản ghi cuối cùng đúng version và không mất/copy trùng |

### 18.1. Tiêu chí nghiệm thu

- Mỗi domain có Data Owner, Steward, system of record và source of truth theo thuộc tính.
- Có chuẩn mã, Global ID/legacy ID mapping, quy tắc duplicate và vòng đời.
- Customer, supplier, material và GL account có trường bắt buộc, validation và quy tắc hiệu lực.
- Thay đổi nhạy cảm có workflow, SoD, approver và audit trail.
- Các consumer nhận đúng version; message retry không tạo trùng; lỗi đồng bộ có owner và SLA.
- Báo cáo chất lượng có metric, mẫu số, ngưỡng và quy trình khắc phục.
- Migration đối chiếu được số bản ghi, quan hệ, trạng thái, mã nguồn–đích và ngoại lệ.
- Người dùng nghiệp vụ xác nhận dữ liệu đủ để chạy P2P, O2C, inventory và posting GL.
- Quy trình merge/unmerge và block/deactivate không phá lịch sử giao dịch.

## 19. Bài tập vận dụng

### Đề bài

Một tập đoàn thương mại đang triển khai ERP mới. Dữ liệu hiện nằm ở bốn hệ thống:

- CRM quản lý khách hàng và người liên hệ.
- ERP cũ quản lý khách hàng tài chính, nhà cung cấp, COA và giao dịch AP/AR.
- PIM quản lý mô tả sản phẩm, thương hiệu và thuộc tính thương mại.
- WMS quản lý kho, vị trí, barcode và tồn kho.

Phát hiện ban đầu:

1. Cùng một khách hàng có hai mã CRM/ERP nhưng cùng mã số thuế.
2. Hai nhà cung cấp có tên gần giống; một hồ sơ vừa yêu cầu đổi tài khoản ngân hàng.
3. Một vật tư có mã PIM và ERP khác nhau; UOM mua là thùng, UOM tồn là chiếc nhưng thiếu hệ số quy đổi trong một số bản ghi.
4. COA của ERP cũ có tài khoản đang dùng và tài khoản không còn phát sinh nhưng vẫn có số dư lịch sử.

**Yêu cầu:**

1. Đề xuất mô hình quản trị (tập trung, liên kết hoặc liên bang) và giải thích.
2. Lập bảng source of truth cho ít nhất sáu nhóm thuộc tính của customer, supplier, material và GL account.
3. Xác định vai trò Data Owner, Steward và approver cho từng domain.
4. Mô tả cách xử lý duplicate customer, supplier gần giống và thay đổi bank account.
5. Xử lý vật tư có UOM conversion thiếu; có được active cho giao dịch kho không?
6. Đề xuất cách chuyển COA, giữ lịch sử và kiểm soát tài khoản không còn dùng.
7. Nêu tối thiểu năm KPI chất lượng và năm test nghiệm thu.

### Gợi ý tự đối chiếu

Một mô hình **liên kết/coexistence** có thể phù hợp trong giai đoạn chuyển đổi vì CRM, ERP cũ, PIM và WMS đang giữ các domain khác nhau. MDM/registry có thể duy trì Global ID, mapping và golden record; sau đó tập đoàn quyết định có chuyển quyền tạo dữ liệu về hub hay không. Mô hình tập trung cũng có thể phù hợp nếu đã có năng lực MDM và lộ trình triển khai.

Ví dụ source of truth: CRM cho contact và account manager; Finance/MDM sau xác minh cho legal identity; ERP Finance cho credit terms/limit; Treasury-controlled workflow cho supplier bank account; PIM cho mô tả thương mại; ERP/Inventory cho valuation class và tồn; WMS cho bin/location; Finance Controller cho COA và hierarchy.

Customer trùng cần xác minh cùng pháp nhân trước khi merge; giữ Global ID, alias, legacy IDs và lịch sử chứng từ. Supplier gần giống phải được so tax ID, pháp nhân, địa chỉ và hồ sơ; không merge theo tên. Bank account change phải vào quy trình xác minh độc lập, phê duyệt tách biệt và kiểm soát thanh toán.

Vật tư thiếu UOM conversion không được active cho giao dịch mua/tồn cần quy đổi cho đến khi xác minh hệ số, hướng quy đổi, độ chính xác và owner. Có thể giữ trạng thái pending hoặc chỉ cho phép phạm vi giao dịch không phụ thuộc quy đổi nếu quy trình cho phép.

COA cần mapping tài khoản có số dư/phát sinh sang target COA, giữ legacy mapping và ngày hiệu lực. Tài khoản ngừng dùng nhưng còn lịch sử nên khóa posting mới, không xóa hoặc tái sử dụng mã; báo cáo lịch sử phải truy nguyên được.

KPI gợi ý: completeness trường bắt buộc, duplicate rate, validity UOM/tax ID, consumer version consistency, publish latency, tỷ lệ thay đổi có approval/audit. Test gợi ý: customer duplicate, supplier bank change, material UOM missing, GL account inactive, message retry, version out of order, migration delta và quyền sửa trường nhạy cảm.

## 20. Checklist trước khi nghiệm thu nguồn chuẩn

- [ ] Bốn domain customer, supplier, material và GL account có phạm vi, định nghĩa và owner rõ ràng.
- [ ] Source of truth và system of record được chỉ định theo thuộc tính, không chỉ theo hệ thống.
- [ ] Có Global ID/legacy ID/external ID và quy tắc mapping.
- [ ] Chuẩn mã, duplicate detection, merge/unmerge và vòng đời được phê duyệt.
- [ ] Customer phân biệt legal entity, parent, bill-to, ship-to, payer và contact.
- [ ] Supplier có quy trình xác minh pháp lý, thuế, điều khoản và bank account độc lập.
- [ ] Material có base UOM, conversion, valuation, lot/serial và trạng thái hợp lệ.
- [ ] GL account có owner, hierarchy, effective date, mapping và posting test.
- [ ] Có Data Owner, Steward, Creator, Approver và Consumer theo RACI.
- [ ] Tạo/sửa/block/deactivate có workflow, SoD và audit trail.
- [ ] Đồng bộ có version, event ID, idempotency, acknowledgement, retry và exception queue.
- [ ] Không có vòng lặp cập nhật hoặc ghi đè hai chiều không kiểm soát.
- [ ] KPI chất lượng có mẫu số, nguồn đo, ngưỡng, owner và hành động.
- [ ] Migration có profiling, cleansing, mapping, rehearsal, delta và business sign-off.
- [ ] Giao dịch lịch sử truy nguyên được; bản ghi inactive không bị xóa trái chính sách.
- [ ] Các hệ thống tiêu thụ xác nhận đúng ID/version và có quy trình xử lý khi đồng bộ lỗi.

## Kết luận

Nguồn chuẩn cho khách hàng, nhà cung cấp, vật tư và tài khoản không đơn giản là chọn một ứng dụng làm nơi nhập dữ liệu. Doanh nghiệp phải xác định **ai có thẩm quyền đối với từng thuộc tính, hệ thống nào lưu bản ghi chính thức, định danh nào liên kết giữa các nền tảng, và thay đổi được kiểm tra/phân phối ra sao**. Khi có ownership, chuẩn mã, vòng đời, matching, version, bảo mật, KPI và đối soát, ERP có thể dùng dữ liệu chủ nhất quán để vận hành mua–bán–kho–kế toán, đồng thời giữ được lịch sử và trách nhiệm giải trình khi dữ liệu thay đổi.
