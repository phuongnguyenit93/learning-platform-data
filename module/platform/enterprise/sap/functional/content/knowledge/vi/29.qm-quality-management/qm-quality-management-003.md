# Xác định đặc tính kiểm tra, giới hạn chấp nhận và phương pháp ghi kết quả

## 1. Bài toán nghiệp vụ và mục tiêu học tập

Trong **Quản lý chất lượng SAP QM**, một inspection lot (lô kiểm tra chất lượng) chỉ có giá trị kiểm soát khi người vận hành biết **cần kiểm tra đặc tính gì**, **dựa vào tiêu chuẩn nào để chấp nhận** và **phải ghi kết quả bằng cách nào**. Nếu định nghĩa sai đặc tính hoặc ghi sai đơn vị, một lô hàng không đạt tiêu chuẩn có thể bị chấp nhận; ngược lại, lô đạt yêu cầu có thể bị giữ tồn kho không cần thiết.

Đối với **SAP_FUNCTIONAL**, công việc không dừng ở khai báo một trường kiểm tra. Người thực hiện cần cấu hình, kiểm chứng dữ liệu chủ, lần theo inspection plan, inspection lot, kết quả thực đo, quyết định sử dụng (*usage decision*), chứng từ vật tư và bút toán liên quan. Việc đối chiếu xuyên **QM – MM – PP – FI/CO** giúp xác định sai lệch bắt nguồn từ **đặc tả chất lượng**, **lấy mẫu**, **nhập liệu**, **đánh giá** hay **xử lý tồn kho**.

Sau bài học, người đọc có thể:

1. Phân biệt **đặc tính định lượng** và **đặc tính định tính**, đồng thời chọn hình thức ghi kết quả phù hợp.
2. Thiết lập logic cho **master inspection characteristic (MIC)**, inspection method, sampling procedure và đặc tính trong inspection plan.
3. Diễn giải đúng **giới hạn dưới, giới hạn trên, giá trị mục tiêu**, quy tắc so sánh và số lượng mẫu cần kiểm.
4. Xác định khi nào phải ghi **từng kết quả đo**, **kết quả tổng hợp**, **mã đánh giá định tính** hay **defect record**.
5. Kiểm thử đánh giá đặc tính và kết nối với usage decision, quality stock, chứng từ MM và các ảnh hưởng tài chính thực tế.

**Phạm vi giải pháp:** Các ví dụ theo mô hình SAP ERP/SAP S/4HANA QM thường gặp. Tên trường, mã giao dịch, cơ chế tự động đánh giá, loại nguồn gốc inspection lot (*inspection lot origin*), kiểm tra bắt buộc và cách ghi kết quả có thể khác theo phiên bản, nghiệp vụ và cấu hình. Những giá trị định mức, ngưỡng, mã dữ liệu và chính sách chấp nhận trong bài là **giả định đào tạo**, không phải tiêu chuẩn pháp lý hoặc mặc định của SAP.

## 2. Chuỗi đối tượng từ tiêu chuẩn đến quyết định chất lượng

| Đối tượng SAP QM | Vai trò | Câu hỏi phải trả lời |
|---|---|---|
| **Material master – QM view / inspection setup** | Xác định vật liệu/plant có kích hoạt kiểm tra cho nghiệp vụ tương ứng không | Nguồn nhập kho/sản xuất này có sinh inspection lot không, với inspection type nào? |
| **Master inspection characteristic (MIC)** | Tái sử dụng định nghĩa đặc tính và các thiết lập kiểm tra | Đo gì, bằng đơn vị nào, định lượng hay định tính, thuộc plant nào? |
| **Inspection method** | Mô tả phương pháp thực hiện, hướng dẫn hoặc tham chiếu chuẩn | Đo bằng thiết bị/quy trình nào, ở điều kiện nào, ai được phép đo? |
| **Sampling procedure / sampling scheme** | Xác định phạm vi và cách đánh giá mẫu theo quy tắc được thiết kế | Cần bao nhiêu mẫu, có acceptance number hoặc quy tắc định giá mẫu không? |
| **Inspection plan / task list** | Ghép operation, MIC, phương pháp, sampling procedure và thông số kiểm tra | Vật liệu này, ở plant và ngày hiệu lực tương ứng, phải kiểm những đặc tính nào? |
| **Inspection lot** | Ghi nhận đối tượng và lần kiểm tra cụ thể phát sinh theo nguồn nghiệp vụ | Kiểm tra lô vật tư, batch, số lượng, tham chiếu chứng từ nào? |
| **Results recording / characteristic valuation** | Ghi kết quả và đánh giá từng đặc tính | Từng giá trị hoặc mã đã được ghi đầy đủ và chấp nhận/chối bỏ chưa? |
| **Defect / quality notification** | Ghi nhận lỗi, nguyên nhân, hành động khắc phục theo quy trình | Lỗi là gì, xảy ra ở đâu, ai xử lý và có bằng chứng gì? |
| **Usage decision (UD)** | Quyết định sử dụng/không sử dụng lô kiểm tra theo thẩm quyền | Lô được chấp nhận, từ chối hay xử lý ngoại lệ như thế nào? |
| **Stock posting, MM/FI/CO** | Xử lý tình trạng tồn kho và các phát sinh vật tư/giá trị | Số lượng và giá trị tồn kho đã được xử lý đúng theo quyết định chưa? |

Luồng khái niệm:

~~~mermaid
flowchart TD
    A[Material master QM / inspection type] --> E[Phát sinh inspection lot]
    B[MIC + inspection method] --> D[Inspection plan và operation]
    C[Sampling procedure và quy tắc chấp nhận] --> D
    D --> E
    E --> F[Lấy mẫu và đo / quan sát]
    F --> G[Results recording]
    G --> H[Valuation từng characteristic]
    H --> I{Đã đủ kết quả và điều kiện quyết định?}
    I -->|Chưa| J[Hoàn thiện kết quả / xử lý ngoại lệ]
    I -->|Đủ| K[Usage decision]
    K --> L[Xử lý tồn kho nếu nghiệp vụ yêu cầu]
    G --> M[Defect / Quality notification nếu cần]
    L --> N[Đối chiếu MM và tác động FI/CO]
~~~

**Cần tách ba cấp quyết định:** một **giá trị đo** có đạt giới hạn hay không, một **đặc tính kiểm tra** được định giá đạt/không đạt theo kết quả và sampling rule, và cả **inspection lot** được quyết định sử dụng thế nào. Không đồng nhất việc một giá trị đạt với việc toàn bộ lô đã được chấp nhận.

## 3. Chọn đúng đặc tính kiểm tra

### 3.1. Định lượng và định tính

**Đặc tính định lượng (quantitative characteristic)** cho kết quả số đo như độ nhớt, đường kính, khối lượng, nhiệt độ, độ dày, độ bền. Cần xác định rõ **đơn vị tính**, **độ chính xác/thang đo**, **điều kiện đo**, **giới hạn quy định** và cách xử lý số đo tại biên.

**Đặc tính định tính (qualitative characteristic)** cho kết quả bằng mã hoặc lớp trạng thái như **nguyên vẹn / rách**, **đúng nhãn / sai nhãn**, **màu đạt / không đạt**. Cần chọn **catalog, code group, selected set** hoặc cấu trúc mã tương ứng được cấu hình; không lưu một giá trị văn bản tùy tiện nếu quy trình yêu cầu mã chuẩn.

| Ví dụ | Loại | Dữ liệu bắt buộc khi thiết kế | Cách ghi phù hợp |
|---|---|---|---|
| Độ nhớt sơn phủ | Định lượng | 95–105 mPa·s tại 25°C, phương pháp đo và quy tắc làm tròn | Ghi từng kết quả đo hoặc tổng hợp nếu tiêu chuẩn cho phép |
| Khối lượng tịnh | Định lượng | 500 ± 5 g, cân và điều kiện kiểm soát | Từng số đo, có ID mẫu và thời điểm |
| Niêm phong thùng | Định tính | Mã **INTACT** hoặc **BROKEN** và phân loại chấp nhận | Chọn mã cho từng mẫu hoặc nhập số đếm theo phương án thống nhất |
| Tem truy xuất | Định tính | Mã **TRACE** / **MISSING**, có yêu cầu bắt buộc hay không | Ghi mã, liên kết số batch/serial nếu có |
| Bề mặt có lỗi | Định tính theo mức lỗi hoặc định lượng theo số lỗi | Catalog lỗi, ngưỡng số lỗi, mẫu áp dụng | Ghi mã lỗi/defect và/hoặc số lượng lỗi theo thiết kế |

Từ “định tính” **không đồng nghĩa** với “người vận hành tự gõ đạt/không đạt”. Nên sử dụng mã có định nghĩa và quy tắc đánh giá rõ ràng, nhất là khi cần báo cáo Pareto, liên kết quality notification hoặc truy nguyên nguyên nhân.

### 3.2. Danh sách câu hỏi khi chọn MIC

Với mỗi yêu cầu chất lượng, phải xác nhận:

1. **Yêu cầu nguồn:** quy cách sản phẩm, bản vẽ, hợp đồng với khách hàng, tiêu chuẩn nội bộ hoặc yêu cầu kiểm soát được phê duyệt; số phiên bản tài liệu và ngày hiệu lực.
2. **Phạm vi áp dụng:** material, plant, nhà cung cấp, batch, nhóm hàng, operation/điểm kiểm tra, nguồn phát sinh lô và giai đoạn sản xuất.
3. **Đối tượng đo:** đo trực tiếp sản phẩm, mẫu đại diện, công đoạn, từng bao, từng thiết bị hay trung bình nhiều mẫu?
4. **Kết quả yêu cầu:** số đo, mã định tính, số khuyết tật, hình ảnh/chứng từ bổ sung hay giá trị từ thiết bị tích hợp?
5. **Giới hạn:** min/max, mục tiêu, ngưỡng cảnh báo, quy tắc đối với biên, ngoại lệ và phương pháp lấy mẫu.
6. **Trách nhiệm:** người lấy mẫu, nhân viên QC, người xác nhận kết quả, người thực hiện usage decision.
7. **Ảnh hưởng:** đặc tính không đạt có chặn UD, yêu cầu phê duyệt ngoại lệ, chuyển stock hay tạo notification không?

Một đặc tính nên có **tên rõ ràng + phương pháp đo + đơn vị/điều kiện + cách đánh giá**. Ví dụ “độ nhớt” là chưa đủ; “độ nhớt tại 25°C, đơn vị mPa·s, phương pháp VIS-01, dải 95–105” giúp người kiểm tra thực hiện nhất quán.

## 4. MIC, inspection method và inspection plan

### 4.1. Master Inspection Characteristic (MIC)

MIC là dữ liệu chủ tái sử dụng cho nhiều inspection plan hoặc nghiệp vụ khi phù hợp. Trong SAP GUI truyền thống, có thể gặp **QS21/QS22/QS23** để tạo/sửa/xem MIC; tên ứng dụng và khả năng truy cập ở S/4HANA/Fiori cần xác minh theo hệ thống.

Những nhóm dữ liệu quan trọng:

| Nhóm | Kiểm tra khi khai báo |
|---|---|
| Nhận dạng | Mã MIC, plant, mô tả, trạng thái, ngày/phiên bản nếu áp dụng |
| Loại đặc tính | Quantitative hay qualitative; tính chất này phải phù hợp kiểu giá trị ghi nhận |
| Control indicators | Có bắt buộc kiểm tra không, có yêu cầu recording/valuation không, ghi single values hay summarized result, các điều khiển khác |
| Giới hạn định lượng | Lower specification limit, upper specification limit, target value nếu được sử dụng |
| Đơn vị và độ chính xác | Unit of measure, số chữ số thập phân, khả năng quy đổi và mức phân giải đo |
| Mã định tính | Catalog/selected set và quy tắc xác định mã chấp nhận/không chấp nhận |
| Liên kết | Inspection method, sampling procedure hoặc thông tin đặt ở plan tùy thiết kế |
| Tham chiếu/copy | Có dùng MIC tham chiếu hay sao chép thuộc tính vào plan? Thay đổi MIC có lan đến plan/lot không? |

Trường và mức kế thừa cụ thể phụ thuộc cách **reference characteristic** hoặc **copy model characteristic** được dùng. Đừng giả định sửa MIC sẽ tự động cập nhật mọi inspection plan hoặc inspection lot đã tạo. Phải kiểm tra **dữ liệu đặc tả mà lô kiểm tra thực tế đang mang**.

### 4.2. Inspection method

Inspection method trả lời **đo như thế nào**, chẳng hạn “đo độ nhớt sau khi ổn nhiệt 25°C, dùng thiết bị đã hiệu chuẩn, đọc ba lần hoặc theo SOP”. Với SAP GUI, **QS31/QS32/QS33** thường là các giao dịch cho inspection method; kiểm tra tính sẵn có của chúng trên phiên bản triển khai.

Một đặc tả đo có thể yêu cầu:

- Mã phương pháp, phiên bản SOP và kỳ hiệu lực.
- Loại thiết bị, trạng thái hiệu chuẩn và độ chính xác tối thiểu.
- Điều kiện môi trường; thời gian ổn định mẫu; điểm lấy mẫu.
- Số lần lặp, xử lý ngoại lệ, nguyên tắc làm tròn hoặc kiểm soát sai số.
- Bằng chứng người đo, thời gian đo, dữ liệu máy/hồ sơ phòng thí nghiệm.

Phương pháp đo khác với **giới hạn chấp nhận**. Đo đúng thiết bị chưa đủ để kết luận đạt; và giới hạn đúng chưa đủ nếu mẫu được đo sai điều kiện.

### 4.3. Inspection plan và operation

Inspection plan thường liên kết material/plant với **operation** và các inspection characteristics cần kiểm. Ở SAP GUI on-premise, **QP01/QP02/QP03** thường được dùng cho inspection plan. Tùy cấu hình, đặc tính có thể tham chiếu MIC, mang giới hạn và indicator tại plan, có liên kết inspection method và sampling procedure.

Ví dụ kế hoạch kiểm tra nguyên liệu sơn phủ:

| Operation | MIC | Phương pháp | Kết quả mong đợi |
|---|---|---|---|
| 0010 – Kiểm lý hóa | **QM-VISC-01** – Độ nhớt | **VIS-25C-01** | 5 giá trị đo, mỗi giá trị 95–105 mPa·s |
| 0020 – Kiểm ngoại quan | **QM-SEAL-01** – Niêm phong | **VISUAL-01** | 5 mã quan sát INTACT/BROKEN |
| 0020 – Kiểm ngoại quan | **QM-TRACE-01** – Tem truy xuất | **LABEL-01** | 5 mã TRACE/MISSING |

Ví dụ minh họa tại **plant P100**, vật liệu **RM-PAINT-01**. Các mã này do doanh nghiệp giả lập đặt và không mang ý nghĩa cấu hình mặc định SAP.

**Chú ý hiệu lực:** Lô tạo ngày 15/12 có thể đang dùng inspection plan hoặc specification được sao chép tại thời điểm tạo lô. Sửa master data ngày 16/12 không đồng nghĩa một lô cũ tự thay đổi giới hạn hoặc sampling procedure. Cần xem bản dữ liệu thực được gán trên inspection lot/characteristic.

## 5. Xác định giới hạn chấp nhận chính xác

### 5.1. Dải hai phía, một phía và giá trị mục tiêu

Với **giới hạn dưới LSL** và **giới hạn trên USL**, một số đo x được xem là nằm trong dải nếu chính sách dùng biên **bao gồm cả hai đầu**:

~~~text
LSL ≤ x ≤ USL
~~~

Trong ví dụ độ nhớt, LSL = **95,0 mPa·s**, USL = **105,0 mPa·s** tại 25°C. Khi doanh nghiệp quy định biên bao gồm hai đầu, x = 95,0 và x = 105,0 đều nằm trong dải; x = 105,1 vượt giới hạn. Nếu tiêu chuẩn quy định dấu so sánh, làm tròn hoặc độ không đảm bảo đo khác, phải dùng **quy tắc đã được phê duyệt**, không tự suy từ ví dụ này.

| Dạng quy cách | Ví dụ | Kiểu đánh giá cần làm rõ |
|---|---|---|
| Hai phía | 95,0 đến 105,0 mPa·s | Cả LSL và USL cùng áp dụng |
| Chỉ giới hạn dưới | Độ bền ≥ 80 MPa | Chỉ có điều kiện tối thiểu |
| Chỉ giới hạn trên | Tạp chất ≤ 0,10% | Chỉ có điều kiện tối đa |
| Mục tiêu và dung sai | 500 ± 5 g | Target = 500 g; LSL = 495 g; USL = 505 g |
| Định tính | Tem hợp lệ hay không | Dùng mã/catalog và đánh giá mã, không giả lập số đo min/max |

**Phân biệt thêm:**

- **Specification limit**: điều kiện **đạt/không đạt** được duyệt trong tài liệu chất lượng.
- **Target value**: mục tiêu kỹ thuật; một giá trị không bằng target vẫn có thể đạt nếu nằm trong dải.
- **Plausibility limit / giới hạn nhập hợp lý**: hỗ trợ phát hiện giá trị nhập bất thường; không được tự đồng nhất với ngưỡng sản phẩm đạt.
- **Warning/control limit** trong thống kê quá trình: hỗ trợ giám sát xu hướng; không thay thế specification limit trừ khi tài liệu nghiệp vụ quy định như vậy.

### 5.2. Độ chính xác, đổi đơn vị và làm tròn

Số đo **105,06 mPa·s** không được mặc nhiên làm tròn thành 105,1 hoặc 105,0 rồi kết luận đạt. Cần xác định **độ chính xác của thiết bị, quy tắc làm tròn, số chữ số thập phân ghi nhận và giá trị hệ thống dùng để đánh giá**. Tương tự, nếu phòng thí nghiệm dùng **Pa·s** còn kế hoạch kiểm tra dùng **mPa·s**, phải quy đổi thống nhất:

~~~text
1 Pa·s = 1.000 mPa·s
0,100 Pa·s = 100 mPa·s
~~~

Việc đổi đơn vị phải xuất hiện trước khi so giới hạn. Nếu không có chuyển đổi thích hợp trong SAP hoặc giao diện LIMS, dữ liệu có thể sai hệ số 1.000 mà vẫn trông giống một con số hợp lệ.

### 5.3. Chỉ tiêu đơn lẻ và chấp nhận theo mẫu

Đạt giới hạn theo **trung bình** khác với yêu cầu **mọi số đo đơn lẻ đều đạt**. Quy tắc phải được ghi rõ trong sampling procedure/valuation logic hoặc phương án nghiệp vụ tương ứng.

Giả sử quy tắc của bài học là:

- Lấy **5 mẫu độc lập**.
- Ghi **5 individual values**, so **từng mẫu** với 95,0–105,0 mPa·s.
- **Acceptance number Ac = 0**: không cho phép mẫu vượt dải.
- **Rejection number Re = 1**: có ít nhất một mẫu vượt dải thì đặc tính bị đánh giá không đạt.

Một bộ số đo 98,4; 105,1; 101,3; 100,5; 99,9 có **trung bình 101,04 mPa·s**, nằm trong dải, nhưng **105,1 vượt USL**. Theo **chính sách bài tập Ac = 0**, đặc tính phải bị đánh giá **không đạt**. Không dùng riêng giá trị trung bình để ghi nhận “đạt”.

Các mức Ac/Re, cách định giá (manual/automatic) và hành vi khi có một giá trị ngoài dải **không phải mặc định áp dụng cho mọi MIC SAP**. Chúng phải được phản ánh trong phương pháp lấy mẫu và logic valuation phù hợp, rồi kiểm thử trên inspection lot.

## 6. Chọn phương pháp ghi kết quả

SAP QM hỗ trợ nhiều cách ghi nhận tùy control indicators, loại characteristic, inspection point, loại mẫu và quy trình vận hành. Cần phân biệt **result recording** với **valuation**: nhập xong dữ liệu không có nghĩa hệ thống đã chấp nhận đặc tính.

| Phương pháp | Dùng khi | Chứng cứ mong đợi | Rủi ro thường gặp |
|---|---|---|---|
| **Single results / individual values** | Mỗi kết quả đo có ý nghĩa; cần thấy mẫu nào vượt giới hạn | Giá trị từng mẫu, thứ tự/ID mẫu, số lượng đã ghi, trạng thái valuation | Nhập trung bình thay cho từng mẫu, che mất kết quả lỗi |
| **Summarized results** | Tiêu chuẩn chỉ yêu cầu kết quả tổng hợp hoặc phép tính thống kê phù hợp | Giá trị tổng hợp, số mẫu/đơn vị và phép tính nếu áp dụng | Tổng hợp sai đơn vị, không có bằng chứng mẫu gốc |
| **Qualitative codes** | Kết quả là lớp trạng thái, ngoại quan, lỗi mã hóa | Catalog, code group, selected set/code, số lượng kết quả | Mã không nằm trong selected set hoặc quy tắc định giá mã không rõ |
| **Attribute/defect count** | Kế hoạch định giá số đơn vị lỗi hoặc số khuyết tật | Cỡ mẫu, số lỗi, Ac/Re hoặc logic đánh giá liên quan | Nhầm **số đơn vị lỗi** với **số khuyết tật** |
| **Inspection points / partial lots** | Cần ghi theo thời gian, địa điểm, công đoạn, mẻ hoặc điểm kiểm tra | Điểm kiểm tra, kết quả gắn đúng điểm/đối tượng | Kết quả được ghi vào sai điểm kiểm tra |
| **Thiết bị/LIMS tích hợp** | Dữ liệu đo đến từ hệ thống khác | Số đo, UoM, timestamp, thiết bị, phiên bản phương pháp, lỗi giao diện | Ghi trùng, mất bản ghi, dữ liệu sai đơn vị hoặc mapping MIC |

Trong môi trường SAP GUI, **QE51N** thường được dùng để ghi kết quả kiểm tra theo inspection lot; các ứng dụng hoặc giao dịch khác có thể được triển khai tùy phiên bản và quyền truy cập. **QA32** thường dùng để tìm, theo dõi inspection lot; **QA11** thường dùng cho usage decision trong các hệ thống hỗ trợ. Nên lấy đường dẫn ứng dụng chính xác từ hệ thống dự án.

### 6.1. Ghi single values

Với đặc tính độ nhớt của bài học, quy trình ghi **5 individual values** cần đảm bảo:

1. Xác nhận đúng **inspection lot, operation, characteristic, batch và sampling scope**.
2. Đọc đơn vị **mPa·s**, xác nhận nhiệt độ 25°C và thiết bị có đủ điều kiện đo.
3. Ghi **mỗi số đo vào một bản ghi** tương ứng; nếu có ID mẫu, điểm kiểm tra hoặc số lần đo, giữ đúng liên kết.
4. Kiểm tra số kết quả đã nhập bằng cỡ mẫu bắt buộc, không ghi 1 giá trị thay cho 5 giá trị.
5. Thực hiện hoặc xác nhận **valuation** tùy cấu hình; kiểm tra xem kết quả nào vượt giới hạn.
6. Lưu, kiểm tra **trạng thái characteristic** và đảm bảo kết quả còn truy vết được.

Khi có giá trị sai do lỗi nhập liệu, phải sử dụng chức năng sửa và lưu vết theo quyền/quy trình; không thay thế giá trị không đạt bằng giá trị trung bình cho đẹp kết quả.

### 6.2. Ghi qualitative codes

Giả sử selected set của đặc tính niêm phong chỉ có:

| Code | Mô tả | Valuation theo thiết kế bài học |
|---|---|---|
| **INTACT** | Niêm phong nguyên vẹn | Accepted |
| **BROKEN** | Niêm phong rách/vỡ | Rejected |

Selected set của nhãn truy xuất:

| Code | Mô tả | Valuation theo thiết kế bài học |
|---|---|---|
| **TRACE** | Nhãn đầy đủ, truy xuất được | Accepted |
| **MISSING** | Thiếu hoặc không đọc được nhãn | Rejected |

Tên mã là giả lập. Trong hệ thống thật, selected set và code group phải được duy trì phù hợp catalog và cấp plant/nghiệp vụ. Kết quả **BROKEN** có thể cần **defect record** hoặc quality notification; đây là quyết định quy trình và cấu hình, không tự xuất hiện chỉ vì nhập mã lỗi.

### 6.3. Ghi kết quả tổng hợp

Chỉ dùng summarized result khi tiêu chuẩn và cơ chế kiểm soát cho phép. Ví dụ nếu yêu cầu là **giá trị trung bình của 5 phép đo**, cần lưu số mẫu, đơn vị và cách tính:

~~~text
Mean = (x1 + x2 + x3 + x4 + x5) / 5
~~~

Nếu quy định là “mỗi mẫu đều nằm trong dung sai”, lưu riêng một mean dù nằm trong dải sẽ không đáp ứng tiêu chí. Việc bật control indicator **summarized recording** phải tương thích với sampling/valuation được phê duyệt.

## 7. Dữ liệu thực hành: một lần nhập kho cần kiểm tra chất lượng

### 7.1. Giả định được dùng xuyên suốt

Nhà máy **P100** mua nguyên liệu sơn **RM-PAINT-01** từ nhà cung cấp **SUP-100**. Mỗi lần nhập hàng là một trường hợp độc lập, có **100 can**, mỗi can được đánh số; inspection type đầu vào được doanh nghiệp giả định cấu hình để tạo inspection lot khi nhận hàng (ví dụ trường hợp kiểm tra từ mua hàng tương ứng **inspection type 01** ở nhiều hệ thống).

| Trường | Giá trị cho bài tập |
|---|---|
| Material / plant | **RM-PAINT-01 / P100** |
| Vendor | **SUP-100** |
| Số lượng mỗi lô nhập | **100 can** |
| Loại nguồn kiểm tra | Kiểm tra hàng mua nhập kho; QM inspection setup đã được kích hoạt |
| Sample | Lấy **5 can khác nhau**, mỗi can đo độ nhớt và quan sát niêm phong, nhãn |
| Operation 0010 | Đo độ nhớt |
| Operation 0020 | Kiểm ngoại quan |
| Định giá số mẫu định lượng | **Ac = 0 / Re = 1**; mọi individual value phải trong dải |
| Định giá đặc tính định tính | **Không chấp nhận mẫu lỗi** trong 5 mẫu đối với hai đặc tính bên dưới |
| Quy tắc usage decision | Nhân viên QM có thẩm quyền xem kết quả tất cả đặc tính; không tự động đồng nhất characteristic valuation với UD |

Các mã **lot**, **PO**, **material document** ở bài tập là mã giả lập, chỉ dùng để truy vết. Không mặc định rằng có một loại stock posting hoặc bút toán cố định cho mọi trạng thái inspection lot.

### 7.2. Danh mục đặc tính đã phê duyệt trong tình huống

| MIC | Loại | Giới hạn/giá trị chấp nhận | Sampling và recording | Đặc điểm bắt buộc |
|---|---|---|---|---|
| **QM-VISC-01** | Quantitative | **95,0 ≤ x ≤ 105,0 mPa·s**, tại 25°C | n = 5, ghi từng giá trị, Ac = 0 | Không dùng mean thay individual results |
| **QM-SEAL-01** | Qualitative | **INTACT** | n = 5, ghi 5 mã INTACT/BROKEN, không cho phép BROKEN | Có thể mở defect/notification theo quy trình |
| **QM-TRACE-01** | Qualitative | **TRACE** | n = 5, ghi 5 mã TRACE/MISSING, không cho phép MISSING | Kiểm tra nhãn gắn đúng batch |

**Giới hạn áp dụng:** 95–105 mPa·s là quy định kỹ thuật **do bài tập giả định**. Trong thực tế, giới hạn có thể khác theo vật liệu, plant, batch, khách hàng, revision hoặc ngày hiệu lực của specification. Không sao chép thông số của bài này vào cấu hình sản xuất.

### 7.3. Inspection lot L-001: toàn bộ mẫu đạt

Giả định hàng nhận ngày **16/12/2026**, material **RM-PAINT-01**, plant **P100**, số lượng 100 can, lot thử nghiệm **L-001**.

| Can mẫu | Độ nhớt (mPa·s) | Niêm phong | Tem truy xuất |
|---|---:|---|---|
| S01 | 98,4 | INTACT | TRACE |
| S02 | 99,2 | INTACT | TRACE |
| S03 | 100,1 | INTACT | TRACE |
| S04 | 103,0 | INTACT | TRACE |
| S05 | 104,6 | INTACT | TRACE |

~~~text
Mean viscosity = (98,4 + 99,2 + 100,1 + 103,0 + 104,6) / 5
               = 505,3 / 5
               = 101,06 mPa·s

Min = 98,4 mPa·s
Max = 104,6 mPa·s
Out-of-spec individual values = 0
Defective seal samples = 0
Defective trace labels = 0
~~~

**Đánh giá theo quy tắc giả định:** ba đặc tính đều đạt. Nhân viên QM có thẩm quyền có thể xem xét **usage decision: Accepted** nếu mọi kiểm tra khác và điều kiện quy trình đã đạt. Việc chuyển stock từ **quality inspection** sang **unrestricted-use** chỉ thực hiện khi hệ thống và quy trình yêu cầu/cho phép, với số lượng được phê duyệt; không coi việc nhập số đo là đã tự động chuyển tồn kho.

### 7.4. Inspection lot L-002: trung bình đạt nhưng một mẫu vượt ngưỡng

Một chuyến hàng **độc lập** khác cũng nhập 100 can, các số đo:

| Can mẫu | Độ nhớt (mPa·s) | Niêm phong | Tem truy xuất |
|---|---:|---|---|
| S01 | 98,4 | INTACT | TRACE |
| S02 | **105,1** | INTACT | TRACE |
| S03 | 101,3 | INTACT | TRACE |
| S04 | 100,5 | INTACT | TRACE |
| S05 | 99,9 | INTACT | TRACE |

~~~text
Mean viscosity = (98,4 + 105,1 + 101,3 + 100,5 + 99,9) / 5
               = 505,2 / 5
               = 101,04 mPa·s

Value S02 = 105,1 > USL 105,0
Nonconforming single values = 1
Business rule: Ac = 0, Re = 1
=> QM-VISC-01 REJECTED theo quy tắc của bài học.
~~~

**Điểm quan trọng:** phép tính mean chỉ là tham chiếu. Nếu user nhập **101,04** vào một ô tổng hợp thay cho năm single values, SAP có thể không nhìn thấy lỗi 105,1, tùy control indicators và quy tắc định giá. Việc ghi thiếu/sai cấu hình có thể dẫn đến **chấp nhận sai**.

Với **L-002**, quy trình cần xử lý kết quả không đạt: xem defect/quality notification nếu được thiết kế; làm rõ có kiểm tra lại (*retest*), cách ly hoặc xử lý ngoại lệ theo thẩm quyền hay không. Không được tự động suy luận UD “Rejected” là duy nhất có thể: một **concession/deviation approval** có chứng cứ và ủy quyền có thể dẫn đến quyết định khác theo chính sách. Nhưng không được đổi thành “Accepted” chỉ vì giá trị trung bình nằm trong dải.

### 7.5. Inspection lot L-003: lỗi định tính

Một chuyến hàng độc lập thứ ba có **cả 5 giá trị độ nhớt** nằm trong dải, **cả 5 can** niêm phong INTACT, nhưng một can có mã nhãn **MISSING**.

- **QM-VISC-01:** accepted theo quy tắc ghi đơn lẻ.
- **QM-SEAL-01:** accepted.
- **QM-TRACE-01:** rejected (có 1 mã MISSING, quy tắc không chấp nhận lỗi).

Đây là lỗi **truy xuất nguồn gốc**, không phải lỗi độ nhớt. Nếu chỉ kiểm tra kết quả định lượng hoặc tổng trạng thái mà không đọc characteristic định tính, nhân viên dễ bỏ qua nguyên nhân giữ lô.

## 8. Trình tự cấu hình và kiểm chứng đầu cuối

| Bước | Cấu hình / master data cần xác minh | Kiểm thử đạt khi |
|---|---|---|
| **1. Xác nhận yêu cầu** | Tiêu chuẩn, revision, đơn vị, LSL/USL, mã định tính, phương pháp, cấp lấy mẫu, thời điểm hiệu lực | Có đặc tả được phê duyệt, bao gồm cách xử lý mẫu tại biên |
| **2. Material master QM** | QM inspection setup tại material/plant, inspection type phù hợp với nguồn phát sinh, các điều kiện liên quan | Đúng giao dịch nghiệp vụ tạo inspection lot theo thiết kế |
| **3. Master characteristic** | MIC quantitative/qualitative, control indicators, unit/decimal, reference, trạng thái | MIC mô tả đúng kiểu dữ liệu và hình thức recording |
| **4. Inspection method** | Phương pháp đo/quan sát, mã SOP, yêu cầu thiết bị và điều kiện đo | Người kiểm tra có hướng dẫn đo và truy nguyên đúng |
| **5. Sampling procedure** | Lấy bao nhiêu mẫu, loại mẫu, quy tắc valuation hoặc sampling scheme nếu áp dụng | Số kết quả yêu cầu và Ac/Re/logic định giá khớp nghiệp vụ |
| **6. Inspection plan** | Material, plant, usage/status, operation, MIC, method, sampling và hiệu lực | Khi tạo lot, characteristic specification được lấy đúng |
| **7. Lot creation** | Nguồn lot, vật liệu, plant, batch, chứng từ gốc, số lượng, ngày | Lot xuất hiện và có đúng characteristic cần kiểm |
| **8. Results recording** | Single/summarized, qualitative code, user, ngày, trạng thái | Ghi đủ n = 5 và thấy rõ các giá trị/mã lỗi |
| **9. Characteristic valuation** | Auto/manual, code assignment, Ac/Re, completeness | L-001 đạt; L-002 và L-003 có đặc tính không đạt đúng lý do |
| **10. Usage decision & stock** | Người được ủy quyền, mã UD, quy trình xử lý stock/rework/return nếu áp dụng | Có quyết định theo thẩm quyền, số lượng tồn kho đúng |
| **11. Truy nguyên liên phân hệ** | PO, goods receipt, material document, quality stock, financial postings/cost object | Chứng từ và số lượng/giá trị đối chiếu được |

### 8.1. Ví dụ công cụ SAP cần biết

Trong **SAP GUI on-premise** có thể gặp các giao dịch sau:

| Chức năng | Ví dụ giao dịch | Lưu ý |
|---|---|---|
| MIC | **QS21 / QS22 / QS23** | Tạo, sửa, xem theo phiên bản có hỗ trợ |
| Inspection method | **QS31 / QS32 / QS33** | Phân biệt method với MIC |
| Inspection plan | **QP01 / QP02 / QP03** | Xem operation/characteristics và hiệu lực |
| Inspection lot worklist | **QA32** | Lọc theo material, plant, trạng thái, ngày, nguồn |
| Results recording | **QE51N** | Ghi characteristic result theo lot |
| Usage decision | **QA11** | Quyết định lô, có thể kèm xử lý tồn kho |

Không áp dụng mù các mã trên vào SAP S/4HANA Cloud hoặc giải pháp có app Fiori và quy tắc phân quyền khác. Sampling procedure, catalogs và selected sets cũng có các chức năng quản trị riêng; cần tìm đúng đối tượng theo ứng dụng được hệ thống cung cấp.

### 8.2. Kiểm tra đã ghi đủ kết quả chưa

Một inspection characteristic có thể ở trạng thái chưa hoàn thành khi:

- Thiếu một hoặc nhiều **individual values** so với sampling scope.
- Mã định tính chưa được nhập hoặc không thuộc selected set hợp lệ.
- Chưa thực hiện hoặc xác nhận **valuation** khi loại đặc tính yêu cầu.
- Ghi nhầm operation hoặc inspection point dẫn tới kết quả không thuộc mẫu dự kiến.
- Còn kết quả lỗi yêu cầu xác minh/phê duyệt theo quy trình.

Ngay cả khi **QM-VISC-01** đã accepted, không được chốt cả inspection lot nếu **QM-SEAL-01** hoặc **QM-TRACE-01** chưa được ghi/đánh giá theo yêu cầu, trừ trường hợp có quy trình ngoại lệ được phê duyệt.

## 9. Phân biệt các mức đánh giá và usage decision

| Cấp | Quyết định | Căn cứ | Tác động thường gặp |
|---|---|---|---|
| **Single measurement** | Giá trị trong hay ngoài dải | x so LSL/USL tại điều kiện đo, UoM đúng | Một kết quả có thể làm characteristic không đạt nếu rule yêu cầu |
| **Characteristic valuation** | Đặc tính accepted/rejected | Single/summarized results, mã định tính, cỡ mẫu, sampling/valuation procedure | Chốt kết quả từng đặc tính; có thể kích hoạt bước xử lý lỗi |
| **Inspection lot usage decision** | Sử dụng lô thế nào | Kết quả các đặc tính, chứng từ chất lượng, ngoại lệ được duyệt, chính sách và người có thẩm quyền | Chấp nhận, từ chối hoặc xử lý theo quy trình |
| **Stock posting** | Chuyển, giữ, trả hoặc xử lý số lượng | UD, loại stock, quyền và cấu hình nghiệp vụ | Tồn kho thay đổi theo movement được thực hiện |
| **MM/FI/CO** | Ghi nhận lượng/giá trị/cost | Goods movement, định giá vật tư, hạch toán, xử lý tổn thất hay claim | Có thể sinh chứng từ vật tư và kế toán; không phải mọi bước QM đều phát sinh FI |

**Hai hiểu nhầm thường gặp:**

1. **Accepted characteristic ≠ Accepted inspection lot.** Một lô gồm nhiều đặc tính và còn điều kiện ra quyết định khác.
2. **Usage decision ≠ đã chuyển hết hàng sang unrestricted stock.** Kiểm tra stock posting riêng, lượng còn quality inspection, blocked hoặc những luồng có cấu hình khác.

Trong nhiều quy trình SAP, chuyển tồn từ quality inspection sang unrestricted-use có thể được thực hiện qua stock posting gắn với UD, với movement type phù hợp như **321** ở tình huống chuẩn. Tuy nhiên cách xử lý thực tế còn tùy loại inspection lot, loại tồn kho, tích hợp EWM và luồng nghiệp vụ. Không tự lập bút toán Nợ/Có hoặc gán movement type cho mọi tình huống.

## 10. Liên kết QM với mua hàng, sản xuất, tồn kho và kế toán

### 10.1. Tình huống nhận hàng mua (QM–MM)

Giả sử PO mua **100 can** RM-PAINT-01 từ SUP-100 và goods receipt được ghi theo quy trình có inspection type. Người kiểm tra cần:

1. Từ **purchase order** xác nhận material, plant, vendor, batch nếu có, đơn vị và lượng nhập.
2. Từ **material document** xác nhận movement, posting date và lượng thực nhập.
3. Từ **inspection lot** xác nhận reference material document, inspection type, lot quantity, inspection plan/specification được sử dụng.
4. Từ **result recording** xác nhận 5 mẫu, 3 đặc tính, giá trị và trạng thái valuation.
5. Từ **usage decision** xác nhận người quyết định, ngày, code, cơ sở chấp nhận/từ chối và ngoại lệ nếu có.
6. Từ **stock overview** xác nhận quantity ở quality inspection, unrestricted-use, blocked hoặc vị trí khác theo thực tế.
7. Từ **FI/MM** xác nhận accounting document liên quan đến goods receipt, chuyển stock, write-off hoặc return nếu có; kiểm tra phương pháp valuation của vật tư.

**Điểm đối chiếu số lượng:** 100 can nhập kho không đồng nghĩa **chỉ 5 can được chấp nhận**. Năm can là **cỡ mẫu kiểm tra** trong ví dụ; quyết định lô có thể áp dụng cho **100 can** hoặc một phần theo chính sách/khả năng nghiệp vụ. Nếu mẫu được tiêu hao, hủy hoặc chuyển thành phế phẩm trong kiểm tra, phải có nghiệp vụ ghi nhận tương ứng để tồn kho không sai.

### 10.2. Tình huống sản xuất (QM–PP)

Khi inspection lot phát sinh từ sản xuất/in-process hoặc goods receipt thành phẩm, cần xác định:

- Inspection type/origin tương ứng và điểm phát sinh trong production process.
- Inspection characteristics có lấy từ inspection plan hay task list/nguồn dữ liệu nào trong cấu hình.
- Inspection point hoặc partial lot nếu kiểm theo ca, máy, công đoạn hoặc thời gian.
- Liên kết production order, batch, yield/scrap, confirmation và goods receipt.
- Quy tắc xử lý lô không đạt: rework, scrap, hold, quality notification, hoặc quyết định ngoại lệ.

Ví dụ, một thành phẩm có giá trị độ dày không đạt có thể phải rework. Chi phí rework, scrap hoặc activity confirmation **có thể** tác động CO và FI tùy quy trình đã triển khai; việc một MIC bị rejected **không tự động tạo khoản chi phí rework** nếu doanh nghiệp chưa thực hiện chứng từ nghiệp vụ phù hợp.

### 10.3. Tách lỗi chất lượng khỏi lỗi hạch toán

| Hiện tượng | Điều cần điều tra |
|---|---|
| Đặc tính bị rejected nhưng tồn kho vẫn còn unrestricted | Lô có stock-relevant không, stock posting đã thực hiện chưa, hàng đã nhập trạng thái nào, quy tắc ngoại lệ ra sao? |
| UD Accepted nhưng quantity chưa chuyển stock | Có pending stock posting, quantity split, lỗi quyền/cấu hình hoặc tích hợp kho không? |
| Kết quả đo đúng nhưng giá trị hàng bị ghi sai | Goods receipt, giá vật tư, valuation area, hóa đơn mua hàng và khác biệt giá có sai không? |
| Có quyết định hủy hàng nhưng chưa thấy chi phí | Chứng từ scrap/write-off/rework đã được ghi chưa, đối tượng CO và FI thực tế nào nhận chi phí? |
| Lượng nhập 100 can nhưng inspection lot có lượng khác | Có partial receipt, split batch, chuyển kho, return hoặc quy tắc tạo lot nào tác động không? |

**Nguyên tắc:** bản ghi kết quả kiểm tra là chứng cứ **chất lượng**; nghiệp vụ MM/PP và bút toán FI/CO là chứng cứ **hàng hóa, số lượng, chi phí**. Hai nhóm phải liên kết được nhưng không thay thế nhau.

## 11. Các lỗi cấu hình và nhập liệu cần khoanh vùng

| Dấu hiệu | Nguyên nhân khả dĩ | Bằng chứng cần thu thập |
|---|---|---|
| Nhập kho nhưng không sinh inspection lot | QM view/inspection setup chưa đúng, inspection type không active, loại nguồn phát sinh không khớp | Material/plant, inspection type, material document và rule tạo lot |
| Inspection lot có nhưng thiếu đặc tính | Chọn sai inspection plan, plan không hiệu lực, thiếu MIC tại operation, plan assignment hoặc nguồn kiểm tra khác | Lot origin, plan/operation/specification thực tế và key date |
| Đặc tính độ nhớt cho nhập chữ thay vì số | Định nghĩa qualitative/quantitative sai hoặc dùng characteristic khác | MIC và control indicators đang áp dụng trên lot |
| Không hiển thị giới hạn 95–105 | Chưa duy trì/spec ở plan, MIC tham chiếu không đồng bộ, đặc tính mang specification khác | Master MIC, plan, ngày, specification được sao chép vào lot |
| Không ghi được đủ 5 mẫu | Sampling scope, control indicators, inspection point, quyền hoặc lỗi trạng thái | Sample size thực tế, recording type, trạng thái lot/characteristic |
| Chỉ ghi một mean dù cần 5 readings | Chọn summarized recording không phù hợp, thao tác sai hoặc interface gửi thiếu | Control indicators, giá trị gốc, log nguồn đo |
| Mã BROKEN vẫn được đánh giá Accepted | Code valuation/selected set sai hoặc manual override | Catalog/code/selected set, quy tắc valuation, user thao tác |
| Mean đạt nhưng characteristic sai lệch | Valuation dựa trên single values hay tổng hợp khác với chính sách mong muốn | Các readings, Ac/Re, procedure và logs đánh giá |
| Đã nhập đủ nhưng không chốt UD | Kết quả/valuation còn mở, chưa đủ điều kiện, phân quyền, trạng thái lot | Trạng thái từng operation/characteristic, user role |
| Sửa MIC mà lot cũ vẫn dùng giới hạn cũ | Lot đã chứa snapshot hoặc kế hoạch/đặc tả khác thời điểm | Ngày tạo lot, plan/specification trên lot và lịch sử thay đổi master data |
| UD chấp nhận nhưng stock không đổi | Quy trình post stock riêng, pending quantity, tích hợp warehouse | Stock posting log, material document, trạng thái tồn thực |

**Thứ tự chẩn đoán:** **material/plant và lot origin → inspection setup → plan/MIC/method/sampling → specification trên lot → dữ liệu ghi từng mẫu → valuation → UD → stock/MM → FI/CO**. Thứ tự này giúp phát hiện lỗi ngay tại khâu nó xuất hiện thay vì sửa tùy tiện ngưỡng hoặc ghi đè kết quả.

## 12. Bộ kiểm thử chức năng khuyến nghị

Khi lập test case, phải ghi rõ phiên bản SAP, plant, material, inspection type, điều kiện phát sinh lot, ngày hiệu lực, loại recording/valuation, cỡ mẫu và trạng thái tồn kho trước/sau. Các kết quả kỳ vọng sau dựa vào **quy tắc giả định của bài học**:

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **TC01** | L-001: 5 độ nhớt trong dải, 5 INTACT, 5 TRACE | Cả 3 characteristic accepted, đủ điều kiện xem xét UD Accepted |
| **TC02** | L-002: có 105,1 mPa·s trong 5 single values | QM-VISC-01 rejected theo Ac=0/Re=1 dù mean đạt |
| **TC03** | L-003: 1 MISSING trong 5 nhãn | QM-TRACE-01 rejected, ghi đúng mã lỗi |
| **TC04** | Mẫu đo đúng **95,0 mPa·s** | Accepted tại biên dưới theo quy định hai đầu bao gồm |
| **TC05** | Mẫu đo đúng **105,0 mPa·s** | Accepted tại biên trên theo quy định hai đầu bao gồm |
| **TC06** | Mẫu đo **105,1 mPa·s** | Vượt giới hạn trên; bị tính là không phù hợp |
| **TC07** | Chỉ ghi 4/5 individual values | Characteristic chưa đủ kết quả theo chính sách; kiểm tra hạn chế valuation/UD phù hợp |
| **TC08** | Nhập mã BROKEN không có trong selected set đang gán (biến thể dữ liệu kiểm thử) | Hệ thống phải xác định được lỗi mã/thiếu mã hợp lệ hoặc hành vi mapping; không coi là INTACT |
| **TC09** | Chỉnh giới hạn MIC sau khi đã tạo inspection lot | Xác minh đặc tả thực tế trên lot, không giả định cập nhật hồi tố |
| **TC10** | Sai đơn vị từ Pa·s sang mPa·s trên interface thử nghiệm | Phát hiện sai conversion và không chấp nhận dữ liệu sai hệ số |
| **TC11** | Characteristic accepted nhưng một characteristic bắt buộc chưa ghi | Không kết luận cả lot hoàn thành/chấp nhận nếu chính sách chưa cho phép |
| **TC12** | UD Accepted nhưng chưa thực hiện stock posting | Phân biệt UD với quantity thực chuyển, ghi nhận trạng thái và chứng từ |
| **TC13** | Lô bị rejected và doanh nghiệp chọn scrap/rework | Có chứng từ nghiệp vụ, đối tượng chi phí và đối chiếu FI/CO phù hợp nếu phát sinh |
| **TC14** | Ghi mã lỗi trên sai inspection point/operation | Kết quả phải liên kết đúng điểm/operation; truy vết và sửa có thẩm quyền |

### 12.1. Mẫu bằng chứng cho từng test case

~~~text
Test ID:
Material / plant / vendor or production order:
Inspection type / inspection lot / source document:
Inspection plan / operation / MIC / method:
Specification date + LSL / USL or accepted code:
Sampling procedure + required sample size:
Individual results or summarized result (with UoM):
Characteristic valuation per MIC:
Usage decision / authorized user / timestamp:
Stock posting / material document, if applicable:
FI/CO document or cost object, if applicable:
Expected vs actual:
PASS / FAIL + reproducible evidence:
~~~

Không dùng **giá trị mẫu trong bảng** làm chứng cứ thay cho kết quả trên inspection lot thực. Đối chiếu cả dữ liệu master và snapshot trên lot, đặc biệt khi có thay đổi tiêu chuẩn giữa hai lần nhập.

## 13. Bài thực hành và phần tự đối chiếu

**Đề bài:** Theo bộ dữ liệu mục 7, giả sử mỗi inspection lot độc lập, sampling procedure yêu cầu 5 mẫu với **Ac=0/Re=1** đối với số đo ngoài 95–105 mPa·s và không cho phép mã BROKEN/MISSING ở 5 mẫu. Không có ngoại lệ hoặc concession đã phê duyệt.

1. **P-01:** Kết quả độ nhớt là **95,0; 100,0; 101,5; 102,2; 105,0 mPa·s**; 5 can đều INTACT và TRACE. Xác định valuation của ba MIC, đồng thời nêu có thể cân nhắc UD theo hướng nào.
2. **P-02:** Kết quả độ nhớt là **99,0; 101,1; 104,8; 105,2; 100,0 mPa·s**; 5 can đều INTACT và TRACE. Tính mean và xác định valuation. Giải thích vì sao mean có thể gây nhầm.
3. **P-03:** 5 số đo độ nhớt đều đạt, 5 niêm phong INTACT; trong 5 nhãn có 4 TRACE và 1 MISSING. Xác định characteristic nào không đạt và cần chứng cứ gì.
4. **P-04:** Nhân viên chỉ nhập 4 giá trị số đo cho MIC định lượng trong khi plan yêu cầu 5. Cần xác minh những gì trước UD?
5. **P-05:** Một inspection lot bị rejected nhưng tồn kho **100 can** vẫn nằm ở quality inspection. Dữ liệu và chứng từ nào phải được đối chiếu trước khi kết luận hạch toán sai?

### Tự đối chiếu

| Câu | Kết quả tham chiếu | Điểm cần giải thích |
|---|---|---|
| **P-01** | Độ nhớt accepted; niêm phong accepted; nhãn accepted | 95,0 và 105,0 nằm trên biên cho phép trong **giả định bao gồm hai đầu**; nếu các kiểm tra khác đạt thì có thể xem xét UD Accepted |
| **P-02** | Mean = **102,02 mPa·s**; **QM-VISC-01 rejected** | 105,2 vượt USL 105,0 và chính sách không chấp nhận mẫu ngoài dải; không dùng mean để bỏ qua |
| **P-03** | **QM-TRACE-01 rejected** | Cần ghi MISSING đúng mẫu, mã selected set, biên bản lỗi/defect theo quy trình; hai MIC khác vẫn đạt |
| **P-04** | Chưa hoàn tất kết quả theo quy tắc bài học | Kiểm tra sample size, ID từng mẫu, control indicators, trạng thái valuation và quyền |
| **P-05** | **Chưa đủ bằng chứng khẳng định hạch toán sai** | Kiểm tra UD, stock posting, movement/material document, số lượng được duyệt, trạng thái tồn, giá trị và bút toán FI/CO thực tế |

Kiểm tra phép tính P-02:

~~~text
(99,0 + 101,1 + 104,8 + 105,2 + 100,0) / 5
= 510,1 / 5
= 102,02 mPa·s
~~~

**Lưu ý với P-05:** Kết quả characteristic/UD có thể yêu cầu xử lý riêng về hàng hóa. Các bút toán giá trị phát sinh theo **goods movement, valuation và accounting configuration**, không phát sinh chỉ vì kết quả đo bị rejected.

## 14. Các nguyên tắc cần nhớ

- Xác định đặc tính từ **tiêu chuẩn đã phê duyệt**: đúng material, plant, giai đoạn, phương pháp, đơn vị, cỡ mẫu và ngày hiệu lực.
- **MIC** định nghĩa yêu cầu kiểm; **inspection method** quy định cách kiểm; **sampling procedure** quy định cách lấy/đánh giá mẫu; **inspection plan** ghép chúng vào operation.
- **Giới hạn chấp nhận**, **giá trị mục tiêu**, **giới hạn kiểm soát nhập liệu** và **giới hạn cảnh báo quá trình** là các khái niệm khác nhau.
- Quy tắc xét **từng kết quả đo** khác với xét **trung bình**. Đừng đánh mất dữ liệu cá thể khi quy định yêu cầu ghi single values.
- **Ghi kết quả → characteristic valuation → usage decision → stock posting** là những bước nghiệp vụ khác nhau; luôn kiểm tra riêng từng bước.
- Với nhiệm vụ SAP Functional, phải liên kết **dữ liệu chủ QM, inspection lot, kết quả, chứng từ MM/PP và ảnh hưởng FI/CO** để xác định đúng nơi xảy ra sai lệch.
