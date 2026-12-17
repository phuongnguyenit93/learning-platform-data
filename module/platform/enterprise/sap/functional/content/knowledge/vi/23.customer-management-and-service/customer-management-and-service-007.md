# Thiết lập service product, service contract, bảo hành và điều kiện tạo service order theo giải pháp dịch vụ

## 1. Mục tiêu và phạm vi

Trong quy trình **Khách hàng và dịch vụ** của SAP, một yêu cầu hỗ trợ chỉ được xử lý chính xác khi hệ thống nhận diện được **dịch vụ sẽ cung cấp**, **khách hàng và đối tượng được phục vụ**, **quyền lợi theo hợp đồng/bảo hành**, cũng như **điều kiện thực hiện và tính phí**. Mục đích không chỉ là tạo được một *service order* mà còn kiểm chứng được luồng chứng từ và dữ liệu tài chính phát sinh sau đó.

Sau bài này, người học có thể:

1. Phân biệt vai trò của *service product*, *service contract*, bảo hành (*warranty*) và *service order*.
2. Xác định dữ liệu chủ, quan hệ giữa các đối tượng và cấu hình cần kiểm tra trước khi tiếp nhận yêu cầu dịch vụ.
3. Thiết kế quy tắc đánh giá quyền lợi và quyết định tạo, chặn, giải phóng hoặc tính phí service order.
4. Thử nghiệm tình huống có/không có hợp đồng, còn/hết bảo hành, sai đối tượng bảo trì và thiếu dữ liệu bắt buộc.
5. Đối chiếu service order với xác nhận thực hiện, vật tư tiêu hao, chứng từ thanh toán và bút toán FI/CO để khoanh vùng sai lệch.

**Giới hạn triển khai:** Bài dùng cách tổ chức quy trình của **SAP S/4HANA Service** làm tham chiếu. SAP ECC Customer Service (CS), SAP S/4HANA Cloud, SAP Service Cloud và các phiên bản/đợt phát hành khác có mô hình đối tượng, ứng dụng, trường dữ liệu, quy tắc xác định và tùy chọn cấu hình không hoàn toàn giống nhau. Vì vậy, tên ứng dụng, trạng thái, mã loại chứng từ và thao tác dưới đây là **nhóm chức năng cần tìm trên hệ thống thực tế**, không phải khẳng định mọi phiên bản đều có cùng màn hình hoặc tự động hóa mặc định.

## 2. Các đối tượng nghiệp vụ và mối quan hệ

| Đối tượng | Trả lời câu hỏi | Dữ liệu cần đối chiếu | Điều dễ nhầm |
|---|---|---|---|
| **Service product** | Cung cấp dịch vụ gì? | Mã sản phẩm dịch vụ, mô tả, đơn vị tính, tổ chức, quy tắc định giá, phân loại hạng mục | Sản phẩm dịch vụ không đồng nghĩa với vật tư tồn kho hoặc hợp đồng. |
| **Business Partner (BP)** và vai trò đối tác | Ai yêu cầu, nhận dịch vụ, thanh toán? | Khách hàng, đơn vị nhận dịch vụ, bên thanh toán, địa chỉ, quan hệ đối tác | Người sử dụng thiết bị có thể khác bên ký hợp đồng hoặc bên thanh toán. |
| **Equipment / serial number / installed base** | Đang phục vụ tài sản nào? | Thiết bị, số sê-ri, địa điểm lắp, khách hàng sở hữu/sử dụng, ngày bắt đầu sử dụng | Một yêu cầu cho thiết bị ngoài phạm vi hợp đồng không đương nhiên hưởng quyền lợi hợp đồng. |
| **Service contract** và hạng mục hợp đồng | Khách hàng được hưởng dịch vụ nào, trong thời gian và giới hạn nào? | Đối tác, kỳ hiệu lực, trạng thái, hạng mục bao phủ, đối tượng áp dụng, SLA, hạn mức, điều khoản tính phí | Có hợp đồng đang hiệu lực chưa đủ để kết luận mọi loại công việc đều miễn phí. |
| **Warranty** | Lỗi nào được xử lý theo bảo hành, cho tài sản nào và trong thời gian nào? | Loại bảo hành, đối tượng, ngày hiệu lực, điều kiện, phạm vi linh kiện/công sửa chữa | Còn bảo hành không có nghĩa mọi service order bị tự động tính giá 0 hoặc tự động được phê duyệt. |
| **Service order** và hạng mục | Làm việc gì, bao nhiêu, cho ai, vào ngày nào, do bộ phận nào thực hiện? | Loại lệnh, đối tác, thiết bị, service product, ngày, trạng thái, đối tượng hợp đồng/bảo hành, giá, chi phí | Tạo được lệnh không đồng nghĩa đủ điều kiện phát hành, thực hiện hay lập hóa đơn. |

Luồng khái niệm:

```mermaid
flowchart TD
    A[Business Partner và vai trò đối tác] --> F[Tiếp nhận yêu cầu dịch vụ]
    B[Equipment / serial / installed base] --> F
    C[Service product] --> G[Chọn hạng mục công việc]
    D[Service contract và quyền lợi] --> H[Kiểm tra phạm vi và thời hạn]
    E[Warranty và điều kiện áp dụng] --> H
    F --> G
    G --> H
    H --> I{Dữ liệu và chính sách hợp lệ?}
    I -->|Có| J[Tạo / giải phóng service order]
    I -->|Cần xác minh| K[Bổ sung dữ liệu / phê duyệt]
    I -->|Không phù hợp| L[Thông báo từ chối hoặc chuyển phương án tính phí]
    J --> M[Xác nhận công việc và sử dụng vật tư]
    M --> N[Định giá / lập hóa đơn nếu có]
    M --> O[Ghi nhận chi phí FI/CO]
    N --> P[Đối chiếu chứng từ và công nợ]
```

**Điểm cốt lõi:** Hợp đồng và bảo hành thường quyết định **quyền lợi, trách nhiệm chi trả hoặc SLA**. Chúng chỉ trở thành điều kiện **ngăn tạo lệnh** nếu giải pháp hoặc quy tắc doanh nghiệp cấu hình/quy định như vậy. Khi đọc yêu cầu “không có hợp đồng thì không tạo service order”, phải xác minh đây là chính sách của doanh nghiệp hay một giả định chưa được kiểm chứng.

## 3. Thiết lập service product

### 3.1. Service product chứa những gì?

*Service product* đại diện cho dịch vụ có thể được báo giá, đặt hàng, thực hiện hoặc tính phí, chẳng hạn kiểm tra tại chỗ, bảo trì định kỳ, sửa chữa theo giờ, lắp đặt hoặc dịch vụ hỗ trợ từ xa. Trong hệ thống, sản phẩm dịch vụ cần được nhận diện đúng loại/phân loại theo giải pháp đang sử dụng; các mã loại sản phẩm hoặc loại vật tư cụ thể phải được xác minh theo phiên bản SAP và thiết kế doanh nghiệp.

| Nhóm dữ liệu | Câu hỏi kiểm tra khi thiết lập |
|---|---|
| Nhận dạng | Mã service product có duy nhất, đang được phép sử dụng, mô tả và ngôn ngữ phù hợp không? |
| Phân loại và đơn vị | Đây có đúng là loại sản phẩm dịch vụ mà loại hạng mục service order hỗ trợ? Đơn vị là giờ, lần, gói hay ngày? |
| Tổ chức | Tổ chức bán hàng/phục vụ, đơn vị quản lý và phạm vi dữ liệu sản phẩm có phù hợp không? |
| Điều khiển chứng từ | Service product được phép xuất hiện trong loại service order và loại hạng mục dự kiến không? Có yêu cầu xác nhận thời gian hay định mức không? |
| Giá và thuế | Điều kiện giá, tiền tệ, nhóm thuế và thời điểm xác định giá được thiết lập/kiểm tra ra sao? |
| Kế toán và quản trị | Hạng mục sẽ dẫn đến doanh thu, chi phí hoặc đối tượng CO nào sau xác nhận và thanh toán? Ánh xạ tài khoản có đầy đủ không? |
| Hiệu lực | Sản phẩm có bị khóa, ngừng sử dụng hoặc giới hạn theo tổ chức/ngày hiệu lực không? |

Ví dụ danh mục dịch vụ giả lập:

| Mã | Dịch vụ | Đơn vị | Đơn giá tham chiếu, chưa thuế | Ghi chú |
|---|---|---|---:|---|
| `SV-DIAG-01` | Chẩn đoán máy tại hiện trường | Lần | 800.000 VND | Có thể nằm trong quyền lợi hợp đồng. |
| `SV-REPAIR-H` | Nhân công sửa chữa | Giờ | 500.000 VND | Số giờ phải căn cứ xác nhận thực tế. |
| `MAT-SEAL-01` | Bộ phớt thay thế | Bộ | 300.000 VND | **Vật tư** riêng, không phải service product; kiểm tra xuất kho và giá vốn nếu sử dụng. |

Giá trên chỉ dùng cho bài thực hành; giá tính hóa đơn phụ thuộc điều kiện giá, hợp đồng, bảo hành, thuế và các tùy chỉnh thực tế. Không suy ra rằng sản phẩm có đơn giá thì nhất thiết khách hàng phải trả đủ đơn giá đó.

### 3.2. Quy trình thiết lập và tự kiểm tra

1. Xác định dịch vụ kinh doanh và đơn vị đo, phân biệt công việc với phụ tùng tiêu hao.
2. Tạo hoặc cập nhật dữ liệu sản phẩm dịch vụ bằng chức năng quản lý sản phẩm phù hợp phiên bản; duy trì các phân đoạn dữ liệu tổ chức cần dùng.
3. Kiểm tra phân loại hạng mục, điều kiện giá, thuế và quy tắc liên quan đến xác nhận công việc, lập hóa đơn, hạch toán.
4. Thử chọn service product trong **một service order ở môi trường kiểm thử**. Xác minh mô tả, đơn vị, giá và loại hạng mục được xác định đúng.
5. Nếu sản phẩm không chọn được, phân biệt lỗi **thiếu/khóa dữ liệu chủ** với lỗi **không được phép dùng trong loại chứng từ/hạng mục**. Hai nhóm lỗi có cách khắc phục khác nhau.

## 4. Thiết lập service contract và phạm vi quyền lợi

### 4.1. Cấu trúc cần mô tả

*Service contract* là thỏa thuận cung cấp dịch vụ trong một thời hạn, theo điều kiện thương mại và vận hành. Tùy giải pháp SAP, dữ liệu có thể được quản lý ở **đầu hợp đồng** và **hạng mục hợp đồng**, liên kết đến sản phẩm dịch vụ, đối tác hoặc đối tượng được bảo trì.

- **Đầu hợp đồng:** loại hợp đồng, số hợp đồng, khách hàng ký kết, bên thanh toán, đơn vị phụ trách, thời gian hiệu lực, trạng thái xử lý và điều khoản chung.
- **Hạng mục hợp đồng:** loại dịch vụ được bao phủ, điều kiện định giá, tần suất hoặc số lượng cho phép, đối tượng thiết bị/nhóm thiết bị, giới hạn trách nhiệm và SLA nếu giải pháp hỗ trợ.
- **Thương mại:** phí định kỳ, phí theo lượt, miễn/giảm giá, chu kỳ lập hóa đơn, ngày bắt đầu tính phí; không đánh đồng **billing plan của hợp đồng** với **hóa đơn của công việc ngoài phạm vi hợp đồng**.
- **Vận hành:** quyền lợi phản hồi/khắc phục, mức ưu tiên, lịch phục vụ, kênh tiếp nhận, yêu cầu phê duyệt và quy tắc gia hạn/chấm dứt.

Sự kiện “hợp đồng hợp lệ” cần xét **đồng thời**:

```text
isContractEntitled =
    contract_is_effective_on(relevant_service_date)
    AND contract_is_eligible_by_status
    AND customer_and_service_recipient_match_policy
    AND serviced_object_in_contract_scope
    AND requested_service_in_contract_scope
    AND quantity_frequency_or_value_limit_not_exceeded
    AND other_contractual_conditions_are_satisfied
```

Đây là **quy tắc phân tích nghiệp vụ minh họa**, không phải tên hàm, thuật toán hay tính năng tự động mặc định của SAP. Cần quyết định rõ dùng **ngày phát sinh yêu cầu**, **ngày thực hiện dự kiến** hay **ngày cung cấp dịch vụ thực tế** làm ngày kiểm tra quyền lợi; mỗi cách chọn ảnh hưởng đến các ca nằm sát thời điểm hết hạn.

### 4.2. Ví dụ về hợp đồng bảo trì

Hợp đồng `SC-2026-018` ký với khách hàng `BP-MT-100`, có hiệu lực từ **01/01/2026 đến hết 31/12/2026**, chỉ áp dụng cho thiết bị `EQ-PUMP-001` và bao gồm:

- Chẩn đoán `SV-DIAG-01`: tối đa một lượt cho mỗi sự cố được tiếp nhận hợp lệ.
- Nhân công `SV-REPAIR-H`: tối đa bốn giờ cho mỗi sự cố hợp lệ.
- Phụ tùng `MAT-SEAL-01`: **không được hợp đồng bao phủ**; quyền miễn phí, nếu có, phải đến từ bảo hành hoặc quyết định thương mại khác.
- SLA phản hồi: **8 giờ làm việc** cho yêu cầu thuộc phạm vi hợp đồng (giả định của ví dụ, không phải SLA mặc định của SAP).

Trước khi gán hợp đồng cho service order, người kiểm tra phải xác nhận loại dịch vụ, thiết bị, ngày và hạn mức. Nếu hệ thống cho phép chọn hợp đồng không phù hợp, phải truy nguyên bước xác định hợp đồng hoặc quy tắc kiểm tra quyền lợi; không được kết luận chỉ dựa trên việc trường số hợp đồng đã có dữ liệu.

## 5. Bảo hành: hiệu lực, điều kiện và trách nhiệm chi trả

### 5.1. Phân biệt bảo hành với hợp đồng dịch vụ

**Bảo hành** thường xuất phát từ việc mua/bàn giao sản phẩm hoặc cam kết chất lượng, hướng tới lỗi được bao phủ theo điều kiện bảo hành. **Hợp đồng dịch vụ** có thể bao gồm kiểm tra định kỳ, mức phản hồi và công việc bảo trì trả phí hoặc trả trước. Hai cơ chế có thể cùng tồn tại trên một thiết bị nhưng khác nhau về thời gian, loại chi phí và bên chịu trách nhiệm.

Đối với bảo hành, cần đối chiếu:

| Trục kiểm tra | Ví dụ dữ liệu/câu hỏi |
|---|---|
| Đối tượng | Mã thiết bị, số sê-ri, sản phẩm gốc, bên sở hữu; bảo hành áp dụng cho đúng đối tượng không? |
| Mốc thời gian | Ngày bán, giao hàng, lắp đặt, kích hoạt và ngày bắt đầu/kết thúc bảo hành; căn cứ nào xác lập ngày? |
| Loại và phạm vi | Bảo hành nhà sản xuất hay nhà cung cấp? Bao công, phụ tùng, vận chuyển, kiểm tra hay chỉ một phần? |
| Nguyên nhân lỗi | Lỗi kỹ thuật hợp lệ, hao mòn thông thường, sử dụng sai hay hư hại bên ngoài? Có cần xác nhận kỹ thuật không? |
| Quy trình chấp nhận | Cần hồ sơ chứng minh, ảnh, kết quả chẩn đoán, phê duyệt hay yêu cầu bảo hành riêng? |
| Tính phí | Hạng mục nào miễn phí cho khách hàng? Chi phí nội bộ và bên phải chịu trách nhiệm được ghi nhận theo mô hình nào? |

**Lưu ý nghiệp vụ:** Ngày trong phạm vi bảo hành chỉ xác nhận **thời gian**, chưa chứng minh **nguyên nhân lỗi đủ điều kiện**. Bảo hành có thể tác động đến báo giá, điều kiện tính phí, phân bổ chi phí hoặc luồng phê duyệt. Không giả định rằng cứ có bản ghi warranty thì hệ thống tự động chặn/cho tạo service order hay tự đặt tất cả hạng mục bằng 0. Ngoài ra, một số giải pháp dùng quy trình *warranty claim* riêng; không đồng nhất chứng từ claim với service order.

### 5.2. Ví dụ bảo hành cùng tồn tại với hợp đồng

Thiết bị `EQ-PUMP-001`, serial `SN-P0101`, được bảo hành từ **01/03/2026 đến hết 28/02/2027**. Giả sử chính sách chỉ bao phủ **bộ phớt `MAT-SEAL-01` bị lỗi sản xuất**, với điều kiện kỹ thuật xác nhận nguyên nhân hợp lệ. Khi đó:

- Ngày **16/12/2026**: hợp đồng ví dụ ở mục 4 và bảo hành đều còn thời hạn; nhân công/chẩn đoán có thể thuộc hợp đồng, bộ phớt có thể thuộc bảo hành sau thẩm định.
- Ngày **15/01/2027**: hợp đồng đã hết hạn nhưng bảo hành còn thời hạn; quyền lợi nhân công theo hợp đồng không còn, còn phụ tùng vẫn phải xét điều kiện bảo hành.
- Ngày **10/04/2027**: cả hai đã hết hạn; nếu doanh nghiệp cho phép sửa chữa có tính phí, vẫn có thể tạo service order tương ứng, dù không được áp dụng quyền lợi miễn phí từ hai nguồn trên.

## 6. Điều kiện tạo và xử lý service order

Điều kiện phải được kiểm tra ở **đúng bước quy trình**. Nhiều lỗi tưởng là “không tạo được lệnh” thực tế xảy ra khi **chọn hạng mục, định giá, giải phóng lệnh, xác nhận thực hiện hoặc lập hóa đơn**.

### 6.1. Bốn lớp điều kiện

| Lớp | Cần kiểm tra | Kết quả khi không đạt |
|---|---|---|
| **Dữ liệu để khởi tạo** | Loại service order hợp lệ, khách hàng/vai trò đối tác bắt buộc, đơn vị/tổ chức dịch vụ, dữ liệu đầu lệnh và hạng mục cần thiết theo thiết kế | Không tạo/lưu được, hoặc phải bổ sung trường trước khi xử lý tiếp. |
| **Dữ liệu hạng mục/đối tượng** | Service product phù hợp loại hạng mục, đơn vị tính, ngày phục vụ, thiết bị/serial/địa điểm nếu quy trình yêu cầu | Không chọn được sản phẩm, sai định giá, thiếu thông tin điều phối hoặc không qua kiểm tra. |
| **Quyền lợi và chính sách** | Phạm vi hợp đồng, bảo hành, giới hạn dịch vụ, hạn mức, tình trạng khách hàng, phê duyệt và điều kiện tín dụng (nếu áp dụng) | Có thể chuyển thành dịch vụ tính phí, chờ duyệt hoặc bị chặn theo cấu hình/chính sách. |
| **Thực hiện, thanh toán, kế toán** | Trạng thái cho phép xác nhận, nguồn lực, phụ tùng, điều kiện hóa đơn, mã thuế và ánh xạ tài khoản | Có thể tạo lệnh nhưng không hoàn tất được thực hiện/hóa đơn/hạch toán. |

Tình trạng tín dụng, SLA hay bảo hành không nhất thiết được kiểm tra tại cùng thời điểm. Ví dụ, kiểm tra tín dụng có thể chặn bước phát hành hoặc lập hóa đơn theo thiết kế thay vì chặn lưu nháp service order.

### 6.2. Ma trận quyết định quyền lợi

Giả sử khách hàng và service product hợp lệ, các chính sách minh họa là: vẫn nhận sửa chữa tính phí khi không có quyền lợi; phần công được hợp đồng bao phủ theo phạm vi; phần phụ tùng chỉ miễn phí nếu bảo hành được phê duyệt.

| Hợp đồng | Bảo hành | Điều kiện đi kèm | Quyết định xử lý minh họa |
|---|---|---|---|
| Còn hiệu lực | Còn hiệu lực | Thiết bị, dịch vụ và lỗi đều trong phạm vi | Tạo lệnh; áp quyền lợi hợp đồng cho dịch vụ và bảo hành cho phụ tùng đủ điều kiện. |
| Còn hiệu lực | Hết hạn | Công việc thuộc phạm vi hợp đồng | Tạo lệnh; công được bao phủ, phụ tùng ngoài phạm vi vẫn tính phí. |
| Hết hạn/không có | Còn hiệu lực | Lỗi/phụ tùng được bảo hành chấp nhận | Tạo lệnh theo chính sách; phần bảo hành có thể miễn phí, phần ngoài bảo hành tính phí. |
| Hết hạn/không có | Hết hạn/không có | Khách chấp thuận sửa chữa có phí | Có thể tạo lệnh tính phí nếu quy trình cho phép; không tự động từ chối vì thiếu hợp đồng. |
| Còn hiệu lực | Còn hiệu lực | Thiết bị hoặc dịch vụ nằm ngoài phạm vi | Không áp quyền lợi sai; chuyển định giá có phí, tìm quyền lợi khác hoặc đưa vào bước duyệt. |
| Bất kỳ | Bất kỳ | Thiếu đối tác/hạng mục bắt buộc hoặc loại lệnh không hợp lệ | Bổ sung/sửa dữ liệu trước bước tạo hoặc hoàn tất lệnh. |
| Bất kỳ | Bất kỳ | Chưa có kết luận nguyên nhân lỗi | Có thể ghi nhận lệnh chờ phân loại; **chưa chốt miễn phí bảo hành** khi bằng chứng chưa đủ. |

Ma trận này là **quy tắc thiết kế cho bài học**, không phải bảng luật chuẩn dùng nguyên xi cho mọi hệ thống SAP. Nếu doanh nghiệp chỉ nhận lệnh trong hợp đồng, hãy ghi nhận rõ điều kiện này trong tài liệu cấu hình và kiểm thử như một chính sách riêng.

### 6.3. Luồng quyết định có thể chuyển thành đặc tả kiểm thử

```text
1. Nhận yêu cầu: customer, service recipient, equipment/serial,
   requested service product, requested execution date, problem description.
2. Kiểm tra loại service order, vai trò đối tác, tổ chức và dữ liệu bắt buộc.
   Nếu thiếu -> yêu cầu bổ sung hoặc từ chối lưu theo cấu hình.
3. Xác minh đối tượng và chọn service product/hạng mục hợp lệ.
4. Tìm hợp đồng ứng viên; kiểm tra đúng ngày, khách hàng, thiết bị,
   loại dịch vụ, trạng thái và hạn mức.
5. Kiểm tra bảo hành: đúng thiết bị/serial, còn thời hạn,
   điều kiện lỗi và chứng cứ/duyệt cần thiết.
6. Tách từng khoản: công chẩn đoán, công sửa chữa, phụ tùng,
   phí khác; xác định nguồn quyền lợi và bên chi trả cho từng khoản.
7. Định giá và ghi nhận căn cứ: hợp đồng, bảo hành, giá thông thường,
   chiết khấu hoặc quyết định duyệt; chưa đủ dữ liệu thì để chờ.
8. Tạo/lưu service order và kiểm tra trạng thái; chỉ giải phóng,
   xác nhận, xuất phụ tùng và lập hóa đơn khi các điều kiện tương ứng đạt.
9. Kiểm tra dòng chứng từ và các bút toán phát sinh.
```

## 7. Trình tự cấu hình và tổ chức kiểm thử

Quy trình sau giúp đội SAP Functional phối hợp với quản trị hệ thống, vận hành dịch vụ, SD, MM và FI/CO. Các nhãn “kiểm tra cấu hình” cần được ánh xạ sang ứng dụng/công cụ customizing có thực trong môi trường cụ thể.

| Bước | Hoạt động | Dấu hiệu đã đạt |
|---|---|---|
| 1. Chốt thiết kế dịch vụ | Xác định mô hình bán dịch vụ theo lượt/giờ/gói, loại order, tổ chức dịch vụ, vai trò partner và ngày đánh giá quyền lợi | Có sơ đồ quy trình và danh sách trường bắt buộc cho từng bước. |
| 2. Chuẩn hóa BP và thiết bị | Xác nhận khách hàng, bên thanh toán, địa chỉ dịch vụ, equipment, serial, lịch sử lắp đặt | Không nhầm tài sản của khách này với tài sản khách khác. |
| 3. Duy trì service product | Khai báo sản phẩm dịch vụ, đơn vị tính, phạm vi tổ chức, loại hạng mục, điều kiện giá | Có thể sử dụng sản phẩm trên loại lệnh dự kiến. |
| 4. Duy trì service contract | Chọn loại hợp đồng, đối tác, ngày, trạng thái, dịch vụ, đối tượng và mức bao phủ; thiết lập quy tắc định giá/thu phí nếu áp dụng | Hợp đồng đúng phạm vi được tìm thấy hoặc chọn được; hợp đồng sai phạm vi không cấp quyền lợi. |
| 5. Duy trì bảo hành | Xác nhận đối tượng và ngày bảo hành, loại lỗi/phụ tùng, quy trình thẩm định | Có thể phân biệt trường hợp được và không được bảo hành. |
| 6. Thiết kế điều khiển service order | Kiểm tra loại lệnh, loại hạng mục, trạng thái, đối tác, điều kiện phát hành/phê duyệt và liên kết hợp đồng/bảo hành | Mỗi kết quả tạo/chặn/chờ duyệt có lý do hiển thị hoặc truy vết được. |
| 7. Thiết kế định giá và tích hợp | Kiểm tra giá, thuế, hạch toán chi phí, xuất vật tư, xác nhận dịch vụ, quy tắc lập hóa đơn và tài khoản FI/CO | Có đối chiếu số lượng, giá trị và chứng từ xuyên các phân hệ. |
| 8. Kiểm thử tích hợp | Chạy ca trong và ngoài quyền lợi, kiểm tra lệnh, chi phí, hóa đơn và đối chiếu | Kết quả khớp ma trận quyết định và chính sách đã ký duyệt. |

Không tự động áp dụng thay đổi cấu hình trực tiếp ở hệ thống sản xuất từ ví dụ học tập; trước tiên cần chốt chính sách, kiểm tra ảnh hưởng chéo và triển khai theo quy trình thay đổi của tổ chức.

## 8. Tình huống xuyên suốt: từ quyền lợi đến hạch toán

### 8.1. Dữ liệu đầu vào

Doanh nghiệp dịch vụ nhận yêu cầu từ `BP-MT-100` cho bơm công nghiệp `EQ-PUMP-001`, serial `SN-P0101`. Ngày thực hiện dự kiến **16/12/2026**. Kỹ thuật viên dự kiến chẩn đoán một lượt, sửa chữa hai giờ và thay một bộ phớt do nghi lỗi sản xuất.

Các dữ liệu giả định của ca:

| Dữ liệu | Giá trị |
|---|---|
| Khách hàng / bên thanh toán | `BP-MT-100` (giả định cùng một pháp nhân) |
| Equipment / serial | `EQ-PUMP-001` / `SN-P0101` |
| Service contract | `SC-2026-018`, hiệu lực 01/01–31/12/2026; bao một lượt chẩn đoán và tối đa bốn giờ công sửa chữa cho sự cố đủ điều kiện |
| Warranty | Hiệu lực 01/03/2026–28/02/2027; chỉ bao bộ phớt lỗi sản xuất sau xác nhận kỹ thuật |
| Công chẩn đoán | `SV-DIAG-01`, 1 lần × 800.000 = **800.000 VND** |
| Công sửa chữa | `SV-REPAIR-H`, 2 giờ × 500.000 = **1.000.000 VND** |
| Phụ tùng | `MAT-SEAL-01`, 1 bộ × 300.000 = **300.000 VND** |
| Tổng giá thông thường | **2.100.000 VND**, chưa thuế, chưa xét quyền lợi |

Giả sử kỹ thuật xác nhận lỗi sản xuất, các dịch vụ hợp lệ theo hợp đồng, hạn mức còn đủ, và chính sách cho phép áp quyền lợi hai nguồn lên **các khoản chi phí khác nhau**. Khi đó:

| Khoản | Giá thông thường | Quyền lợi áp dụng | Giá khách phải trả trước thuế (minh họa) |
|---|---:|---|---:|
| Chẩn đoán | 800.000 | Hợp đồng dịch vụ | 0 |
| Sửa chữa 2 giờ | 1.000.000 | Hợp đồng dịch vụ, trong hạn mức 4 giờ | 0 |
| Bộ phớt | 300.000 | Bảo hành đã được chấp nhận | 0 |
| **Tổng** | **2.100.000** | | **0 VND** |

**Không được hiểu tổng tiền khách trả bằng 0 là không có chi phí nội bộ.** Hai giờ kỹ thuật viên, phụ tùng xuất kho hoặc chi phí nhà thầu vẫn có thể tạo bút toán/đối tượng chi phí, tùy kiến trúc nghiệp vụ. Nếu lỗi được kết luận do sử dụng sai, bộ phớt không thuộc bảo hành: khoản **300.000 VND** trở thành hạng mục tính phí theo chính sách; công vẫn được hưởng hợp đồng nếu điều kiện khác giữ nguyên.

Nếu thực hiện cùng công việc vào **10/04/2027**, cả hợp đồng và bảo hành trong ví dụ đều đã hết hạn. Tổng giá tham chiếu trước thuế là **2.100.000 VND** nếu khách đồng ý sử dụng dịch vụ có phí và không có quyền lợi khác; hệ thống không được tự tái sử dụng quyền lợi đã hết hạn.

### 8.2. Đối chiếu dấu vết chứng từ

Sau khi xử lý, nhân viên SAP Functional cần truy từ **service order và từng hạng mục** đến các dữ liệu/chứng từ liên quan:

1. **Service order:** BP, thiết bị/serial, ngày dịch vụ, service product, loại hạng mục, số lượng dự kiến và thực tế, trạng thái, tham chiếu hợp đồng hoặc bằng chứng áp dụng bảo hành.
2. **Xác nhận dịch vụ:** số giờ chẩn đoán/sửa chữa thực tế, người thực hiện, ngày thực hiện, hoàn thành hay chưa; đối chiếu với lượng công đã định giá và giới hạn hợp đồng.
3. **Vật tư:** số lượng `MAT-SEAL-01` đã yêu cầu, cấp phát, xuất kho/tiêu thụ; xác nhận đúng thiết bị và số chứng từ vật tư nếu quy trình có phát sinh.
4. **Định giá và quyền lợi:** kiểm tra từng dòng giảm trừ/miễn phí theo **nguồn áp dụng** (hợp đồng, bảo hành, phê duyệt đặc biệt), không chỉ kiểm tra tổng giá 0.
5. **Billing:** xác định dòng nào được lập hóa đơn, không được lập hóa đơn hoặc đã được thanh toán bằng phí hợp đồng. Hóa đơn định kỳ của hợp đồng, nếu có, là luồng khác với hóa đơn một lần của service order.
6. **FI/CO:** đối chiếu doanh thu/công nợ của hạng mục được lập hóa đơn, chi phí nhân công và vật tư, đối tượng tập hợp chi phí và tài khoản. Bút toán, thời điểm ghi sổ và cách ghi nhận doanh thu phụ thuộc mô hình tích hợp và cấu hình thực tế.

Ví dụ, khi lập hóa đơn cho bộ phớt **300.000 VND** ngoài bảo hành, phần doanh thu và khoản phải thu phát sinh theo cơ chế SD/FI hoặc cơ chế thanh toán tương ứng; thuế và tài khoản được xác định từ cấu hình. Khi xuất bộ phớt, giá trị tồn kho/chi phí có thể được phản ánh qua MM/FI/CO theo quy trình xuất vật tư. Không lấy **giá bán 300.000 VND** làm mặc định cho **giá vốn** vì hai giá trị có thể khác nhau.

## 9. Bộ kiểm thử chức năng đề xuất

Trước khi chạy, cần ghi rõ loại order, loại item, ngày kiểm tra quyền lợi, điều kiện tìm hợp đồng, loại bảo hành, phiên bản SAP, các kiểm soát được cấu hình tại bước **lưu / phát hành / xác nhận / billing**. Kết quả kỳ vọng sau đây áp dụng cho **chính sách minh họa** ở mục 6 và 8.

| Ca | Dữ liệu/biến thể | Kết quả cần xác minh |
|---|---|---|
| `TC01` | 16/12/2026; hợp đồng và bảo hành hợp lệ; lỗi sản xuất đã xác nhận | Order hợp lệ; áp đúng hợp đồng cho công, bảo hành cho phụ tùng; tiền khách trả 0 trước thuế theo giả định. |
| `TC02` | 15/01/2027; hợp đồng hết hạn, bảo hành còn hạn; lỗi sản xuất được chấp nhận | Không hưởng phí công theo hợp đồng; phụ tùng đủ điều kiện bảo hành; phần công có thể tính phí. |
| `TC03` | 10/04/2027; hợp đồng và bảo hành hết hạn | Có thể tạo lệnh tính phí nếu chính sách cho phép; giá tham chiếu 2.100.000 VND trước thuế. |
| `TC04` | Đổi sang equipment không thuộc `SC-2026-018` dù cùng khách hàng | Không cấp nhầm quyền lợi hợp đồng; xác minh cơ chế cảnh báo, chặn hoặc tính phí theo cấu hình. |
| `TC05` | Ngày mở yêu cầu 30/12/2026, ngày thực hiện 02/01/2027 | Kiểm tra quy tắc **ngày căn cứ**; không áp hợp đồng theo ngày mở yêu cầu nếu chính sách xét ngày thực hiện. |
| `TC06` | Service product chưa có dữ liệu cần thiết hoặc không được cho phép trong loại hạng mục | Phát hiện thiếu dữ liệu hay sai kiểm soát hạng mục; không tạo một hạng mục hợp lệ với dịch vụ sai. |
| `TC07` | Thiếu bên thanh toán/bên nhận dịch vụ ở nơi được cấu hình bắt buộc | Hiển thị lỗi hoặc yêu cầu bổ sung đúng bước; không suy đoán một vai trò partner cho mọi khách hàng. |
| `TC08` | Hợp đồng ở trạng thái nháp, bị hủy hoặc chưa được phép sử dụng | Không nhận quyền lợi chỉ vì số hợp đồng tồn tại; kiểm tra trạng thái đủ điều kiện. |
| `TC09` | Bảo hành còn thời gian nhưng nguyên nhân lỗi là sử dụng sai | Không tự miễn phí phụ tùng; ghi lại kết luận và nguồn phê duyệt. |
| `TC10` | Service order lưu được nhưng thiếu điều kiện phát hành, billing hoặc ánh xạ tài khoản | Xác định chính xác bước lỗi; kiểm tra được trạng thái và thông báo, không gán nhầm thành “không tạo order”. |

Với mỗi ca, lưu **mã chứng từ, ngày, dữ liệu chủ đầu vào, trạng thái từng bước, kết quả định giá và các tham chiếu chứng từ liên quan**. Cần ít nhất một ca đạt và một ca không đạt cho mỗi quy tắc kiểm soát trọng yếu để loại bỏ kết luận dựa vào một ví dụ duy nhất.

## 10. Chẩn đoán sai lệch và cách khoanh vùng

| Hiện tượng | Nguồn gốc thường gặp | Cách đối chiếu |
|---|---|---|
| Không chọn được service product | Sản phẩm bị khóa, sai loại/phạm vi tổ chức, loại item không hỗ trợ | Đối chiếu master data sản phẩm với loại order và điều khiển item. |
| Không tìm thấy hợp đồng dù biết số | Sai BP, equipment, ngày, trạng thái, đơn vị tổ chức hoặc quy tắc xác định hợp đồng | Truy lại điều kiện lựa chọn và hạng mục hợp đồng; so với ngày có hiệu lực. |
| Tìm thấy hợp đồng nhưng tính phí toàn bộ | Dịch vụ ngoài phạm vi, vượt hạn mức, không gán quyền lợi cho đúng item hoặc chưa kích hoạt cơ chế định giá | Kiểm tra từng hạng mục, số lượng và kết quả pricing; không chỉ xem header. |
| Thiết bị còn bảo hành nhưng bị tính phí | Sai serial, ngày bắt đầu/kết thúc, loại lỗi không được bao, chưa thẩm định hoặc chưa có tích hợp pricing | Đối chiếu warranty, lịch sử tài sản và quyết định bảo hành ở cấp hạng mục. |
| Service order đã lưu nhưng không phát hành | Thiếu phê duyệt, đối tác, nguồn lực, kiểm tra trạng thái hoặc kiểm soát tín dụng | Xem trạng thái và thông báo tại bước phát hành; so sánh ca hợp lệ. |
| Đã xác nhận công nhưng không phát sinh hóa đơn | Loại item không tính phí, đã bao hợp đồng, chưa hoàn tất điều kiện billing hoặc thiếu dữ liệu chuyển giao | Kiểm tra xác nhận, đặc tính billing của item và chứng từ theo dòng xử lý. |
| Hóa đơn khác giá order | Thay đổi điều kiện giá, ngày xác định giá, thuế, lượng thực hiện thực tế, quyền lợi hoặc logic billing | So sánh giá và số lượng theo từng item tại từng thời điểm, kể cả thuế. |
| Chi phí FI/CO không khớp việc đã làm | Xác nhận thiếu giờ, sai đối tượng CO, xuất vật tư thiếu/thừa, chưa có bút toán hoặc chênh giá vốn | Đối chiếu confirmation, chứng từ MM, bút toán FI và đối tượng tập hợp chi phí. |

**Quy tắc truy nguyên:** kiểm tra theo thứ tự **dữ liệu chủ → phạm vi và hiệu lực → trạng thái chứng từ → định giá → thực hiện → billing → FI/CO**. Ghi rõ *mã đối tượng*, *ngày hiệu lực* và *bước phát sinh sai lệch*; nếu không, hai trường hợp có cùng biểu hiện “tính phí sai” có thể bị xử lý nhầm bằng một thay đổi cấu hình chung.

## 11. Bài thực hành và phần tự đối chiếu

**Đề bài:** Với dữ liệu ở mục 8, hãy quyết định cách xử lý ba yêu cầu sau và giải thích nguồn quyền lợi cho từng hạng mục, số tiền tham chiếu chưa thuế, đồng thời nêu ít nhất hai chứng từ/bằng chứng để kiểm tra sau khi thực hiện:

1. Yêu cầu `R-01` thực hiện ngày **16/12/2026**, lỗi bộ phớt là lỗi sản xuất và đã được chấp nhận bảo hành.
2. Yêu cầu `R-02` thực hiện ngày **15/01/2027**, cùng khối lượng công việc và cùng kết luận lỗi.
3. Yêu cầu `R-03` thực hiện ngày **10/04/2027**, cùng khối lượng công việc; khách đồng ý sửa chữa tính phí. Giả định không có chương trình ưu đãi khác.

Giữ các giả định: công chẩn đoán 1 lần, sửa chữa 2 giờ, bộ phớt 1 bộ; mỗi sự cố độc lập và chưa vượt hạn mức; không cộng gộp số lượng/chi phí của ba sự cố. Quy tắc nghiệp vụ giả định cho phép tạo lệnh có phí dù không có hợp đồng còn hiệu lực.

<details>
<summary>Tự đối chiếu sau khi hoàn thành</summary>

| Yêu cầu | Công chẩn đoán + sửa chữa | Bộ phớt | Tổng khách trả, chưa thuế | Bằng chứng cần thấy |
|---|---:|---:|---:|---|
| `R-01` | 0 — hợp đồng còn hiệu lực | 0 — bảo hành hợp lệ | **0 VND** | Item gắn đúng quyền lợi; kết luận bảo hành; confirmation, chứng từ vật tư/chi phí nếu phát sinh. |
| `R-02` | 1.800.000 — hợp đồng hết hạn | 0 — bảo hành còn hiệu lực | **1.800.000 VND** | Ngày thực hiện, ngày kết thúc hợp đồng, kết luận bảo hành, pricing và billing của công. |
| `R-03` | 1.800.000 — ngoài hợp đồng | 300.000 — ngoài bảo hành | **2.100.000 VND** | Ngày hết hạn cả hai quyền lợi; chấp thuận tính phí, confirmation, hóa đơn và bút toán liên quan. |

Hóa đơn thực tế còn chịu ảnh hưởng của quy tắc thuế, giá hiệu lực, số lượng thực hiện và cấu hình nghiệp vụ. Nếu có chênh lệch, hãy tìm **hạng mục và điều kiện gây chênh**, không kết luận từ tổng tiền.

</details>

## 12. Ghi nhớ khi đưa vào dự án SAP Functional

- **Service product** mô tả dịch vụ và cách xử lý hạng mục; **service contract** cấp quyền lợi theo thỏa thuận; **warranty** xác định trách nhiệm theo điều kiện bảo hành; **service order** ghi nhận yêu cầu và thực hiện công việc.
- Quyết định phải được đưa về **từng hạng mục và đối tượng phục vụ**, với ngày hiệu lực, hạn mức, kết luận kỹ thuật và đối tác rõ ràng.
- Phân biệt lỗi **không lưu được**, **không phát hành được**, **không tính giá đúng** và **không lập hóa đơn/hạch toán được**.
- Số tiền khách thanh toán bằng 0 không xóa chi phí thực hiện; cần đối chiếu công, vật tư, doanh thu, công nợ và chi phí theo chứng từ thực tế.
- Mọi quy tắc chặn tạo order, tự tìm hợp đồng, tự công nhận bảo hành hoặc tự miễn phí phải được xác minh trong **phiên bản và cấu hình của hệ thống triển khai**, rồi kiểm thử bằng cả trường hợp hợp lệ và không hợp lệ.
